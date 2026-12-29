"""Hosted failure replay: no router on clear repeat requests, no browser voice,
and a separate native renderer that cannot contaminate dialogue."""
import unittest
import base64
from aiohttp import web,WSMsgType
from aiohttp.test_utils import TestClient,TestServer
from app import create_app
from conversation import OPENING,recover_profile,next_question,safe_discovery_variant
from routing import infer_route,conversational_answer
from engine import merge_profile,recommend,CARDS

class IntentRegression(unittest.TestCase):
    def test_transcribed_questions_never_require_model_route(self):
        self.assertEqual(infer_route("Can you recommend me a suitable card for my requirements?"),"card_discovery")
        self.assertEqual(infer_route("Hi, Mira. What is your job?"),"general_chat")
        self.assertEqual(infer_route("Hi, Mira. Why are we discussing credit cards here?"),"general_chat")
        self.assertIn("advisor",conversational_answer("Hi, Mira. What is your job?"))
        self.assertIn("no pressure",conversational_answer("Hi, Mira. Why are we discussing credit cards here?"))
    def test_age_band_not_fake_exact(self):
        p=merge_profile({"age":32},recover_profile("age","I am in my early 30s."))
        self.assertEqual(p,{"age_range":[30,33]})
    def test_safe_discovery_paraphrase(self):
        self.assertTrue(safe_discovery_variant("income","Absolutely! What's your approximate monthly take-home income?"))
        self.assertFalse(safe_discovery_variant("income","The HDFC Cashback Card gives 5% cashback. What's your monthly income?"))
        self.assertFalse(safe_discovery_variant("income","Are you salaried?"))
    def test_optional_travel_priority_advances(self):
        p={"name":"Richa","employment":"self_employed","income":140000,"age_range":[30,33],"preference":"travel"}
        self.assertEqual(next_question(p)[0],"travel_focus")
        p=merge_profile(p,recover_profile("travel_focus","Can you recommend me a suitable card for my requirements?"))
        self.assertEqual(next_question(p)[0],None)
        miles=recommend({**p,"travel_focus":"miles","focus":["travel"]})
        self.assertIn("airline_miles",CARDS[miles["best_id"]]["verified_capabilities"])

class HostedTravelReplay(unittest.IsolatedAsyncioTestCase):
    async def test_entire_reported_failure_and_recovery(self):
        native=base64.b64encode(bytes(480)).decode()
        wrong=base64.b64encode(bytes([1,0])*240).decode()
        replies=iter([
            "My name is Richa.",
            "I would like to have travel rewards.",
            "I am self-employed. I'm a travel blogger.",
            "Around 1.4 lakh rupees a month.",
            "I am in my early 30s.",
            "", # no transcript triggers one clarification
            "Can you recommend me a suitable card for my requirements?",
            "Can you recommend me a suitable card for my requirements?",
            "Hi, Mira. What is your job?",
            "Hi, Mira. Why are we discussing credit cards here?",
            "What is the annual fee?",
            "Can you guarantee my exact credit limit?",
            "Please arrange a callback",
            "weekend",
        ])
        main_inputs=[]; render_inputs=[]; setup_voices=[]
        async def fake(request):
            w=web.WebSocketResponse();await w.prepare(request)
            setup=await w.receive_json()
            separate="tools" not in setup["setup"]
            setup_voices.append(setup["setup"]["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"])
            await w.send_json({"setupComplete":{}})
            async def say(t,pcm=native):
                await w.send_json({"serverContent":{"outputTranscription":{"text":t,"finished":True},"modelTurn":{"parts":[{"inlineData":{"mimeType":"audio/pcm;rate=24000","data":pcm}}]},"turnComplete":True}})
            async for msg in w:
                if msg.type!=WSMsgType.TEXT:continue
                d=msg.json();rt=d.get("realtimeInput",{});t=rt.get("text","")
                if separate:
                    render_inputs.append(t)
                    assert t.startswith("VOICE_RENDER_VERIFIED:")
                    await say(t.split("REPLY: ",1)[1])
                    continue
                main_inputs.append(d)
                if "Begin the live" in t:await say(OPENING)
                elif "activityEnd" in rt:
                    words=next(replies)
                    if words:await w.send_json({"serverContent":{"inputTranscription":{"text":words,"finished":True}}})
                    # Reproduce the bad behavior *every* time: no route/tool
                    # call, just a spurious apology. The relay must still answer.
                    await say("Sorry, could you repeat that?",wrong)
            return w
        app=web.Application();app.router.add_get("/live",fake)
        async with TestServer(app) as server:
            async with TestClient(TestServer(create_app(api_key="test",upstream_url=str(server.make_url("/live"))))) as client:
                ws=await client.ws_connect("/ws")
                await ws.send_json({"type":"start","demo_consent":True,"manual_turns":True,"language":"English"})
                async def result(noise=False):
                    entries=[]
                    for _ in range(60):
                        e=await ws.receive_json(timeout=4);entries.append(e)
                        if e["type"]=="turn_complete":break
                    else:self.fail("Turn did not complete")
                    spoken=[e["text"] for e in entries if e["type"]=="transcript" and e.get("who")=="agent" or e["type"]=="verified_reply"]
                    audio=[e["data"] for e in entries if e["type"]=="audio"]
                    self.assertNotIn(wrong,audio)
                    if noise:self.assertEqual(len(spoken),1);self.assertIn("repeat",spoken[0]);self.assertTrue(audio)
                    else:
                        self.assertEqual(len(spoken),1);self.assertTrue(audio)
                        self.assertNotRegex(spoken[0],r"(?i)could you repeat|didn.t quite catch")
                    return (spoken[0] if spoken else ""),[e for e in entries if e["type"]=="state"][-1]
                async def speak(noise=False):
                    await ws.send_json({"type":"activity_start"})
                    await ws.send_json({"type":"audio","data":native})
                    await ws.send_json({"type":"activity_end"})
                    return await result(noise)
                text,state=await result();self.assertEqual(text,OPENING)
                text,state=await speak();self.assertIn("Richa",text)
                text,state=await speak();self.assertIn("salaried",text)
                text,state=await speak();self.assertIn("after tax",text)
                text,state=await speak();self.assertIn("How old",text)
                text,state=await speak();self.assertIn("airline miles",text)
                self.assertEqual(state["profile"]["age_range"],[30,33])
                await speak(noise=True)
                text,state=await speak();self.assertEqual(state["recommendation"]["status"],"recommended");self.assertIn("Card",text)
                text,state=await speak();self.assertIn("Card",text)
                text,state=await speak();self.assertIn("advisor",text)
                text,state=await speak();self.assertIn("no pressure",text)
                text,state=await speak();self.assertTrue("fee" in text.lower() or "issuance" in text.lower())
                text,state=await speak();self.assertIn("callback",text);self.assertEqual(state["handoff"]["status"],"offered")
                text,state=await speak();self.assertIn("time",text)
                text,state=await speak();self.assertEqual(state["pending"]["preferred_slot"],"weekend")
                await ws.send_json({"type":"stop"});await ws.close()
        self.assertTrue(render_inputs)
        self.assertFalse(any("VOICE_RENDER" in d.get("realtimeInput",{}).get("text","") for d in main_inputs))
        self.assertEqual(len(set(setup_voices)),1)
