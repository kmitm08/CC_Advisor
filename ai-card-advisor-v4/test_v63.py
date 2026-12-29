"""Regression for Richa's live transcript: real relay, scripted provider
with missing/misclassified tool calls and audio input transcription."""
import base64
import unittest
from aiohttp import web,WSMsgType
from aiohttp.test_utils import TestClient,TestServer
from app import create_app,setup_message
from conversation import OPENING,recover_profile
from engine import recommend

class RecoveryTest(unittest.TestCase):
    def test_richa_answers(self):
        for text in ("I'm a salaried person.","I mentioned earlier, I'm a salaried person.","I said, I am a salaried person.","Salaried. I said I'm salaried."):
            self.assertEqual(recover_profile("employment",text),{"employment":"salaried"})
        self.assertEqual(recover_profile("name","It's Richa."),{"name":"Richa"})
        self.assertEqual(recover_profile("need","What matters to me is cashback on grocery and food spendings."),{"preference":"cashback","focus":["groceries","dining"]})
    def test_no_invention(self):
        self.assertEqual(recover_profile("employment","I am not salaried"),{})
        self.assertEqual(recover_profile("employment","Which occupation is eligible?"),{})
        self.assertEqual(recover_profile("income","130000 per year"),{})
        self.assertEqual(recover_profile("income","1.3 lakh"),{"income":130000})
        self.assertEqual(recover_profile("income","I'd rather not share"),{"declined_fields":["income"]})
        self.assertEqual(recover_profile("age","skip"),{"declined_fields":["age"]})
    def test_spending_focus_changes_match(self):
        p={"name":"Richa","preference":"cashback","employment":"salaried","income":130000,"age":32}
        self.assertEqual(recommend(p)["best_id"],"sbi_cashback")
        self.assertEqual(recommend({**p,"focus":["groceries","dining"]})["best_id"],"hsbc_liveplus")
    def test_pinned_gemini_voice(self):
        voice=setup_message("gemini-4-live",True)["setup"]["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"]
        self.assertEqual(voice,"Aoede")

class RichaLiveReplay(unittest.IsolatedAsyncioTestCase):
    async def test_replay_missing_route_and_profile_tool_with_native_render(self):
        utterances=iter(["It's Richa.","What matters to me is cashback on grocery and food spendings.","I'm a salaried person.","Around 1.3 lakh.","32"])
        native=base64.b64encode(bytes(480)).decode()
        unverified=base64.b64encode(bytes([1,0])*240).decode()
        rendered=[];received=[];counter=0
        async def fake(request):
            nonlocal counter
            w=web.WebSocketResponse();await w.prepare(request)
            setup=await w.receive_json()
            self.assertEqual(setup["setup"]["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"],"Aoede")
            await w.send_json({"setupComplete":{}})
            async def say(text,pcm=native):
                await w.send_json({"serverContent":{"outputTranscription":{"text":text,"finished":True},"modelTurn":{"parts":[{"inlineData":{"mimeType":"audio/pcm;rate=24000","data":pcm}}]},"turnComplete":True}})
            async for m in w:
                if m.type!=WSMsgType.TEXT:continue
                item=m.json();received.append(item);rt=item.get("realtimeInput",{});text=rt.get("text","")
                if "Begin the live" in text:await say(OPENING);continue
                if text.startswith("VOICE_RENDER_VERIFIED:"):
                    script=text.split("REPLY: ",1)[1];rendered.append(script);await say(script);continue
                if "activityEnd" in rt:
                    value=next(utterances);counter+=1
                    # The transcript is correct, but the provider omits tools
                    # entirely or misclassifies a clear employment answer.
                    await w.send_json({"serverContent":{"inputTranscription":{"text":value,"finished":True}}})
                    if counter==3:
                        await w.send_json({"toolCall":{"functionCalls":[{"id":"wrong-route","name":"route_intent","args":{"intent":"unclear"}}]}})
                    else:await say("Sorry, could you repeat that?",unverified)
                elif "toolResponse" in item:await say("Are you salaried, self-employed, a student, or retired?",unverified)
            return w
        app=web.Application();app.router.add_get("/live",fake)
        async with TestServer(app) as server:
            async with TestClient(TestServer(create_app(api_key="test",upstream_url=str(server.make_url("/live"))))) as client:
                ws=await client.ws_connect("/ws")
                await ws.send_json({"type":"start","demo_consent":True,"manual_turns":True,"language":"English"})
                async def result():
                    events=[]
                    for _ in range(40):
                        e=await ws.receive_json(timeout=3);events.append(e)
                        if e["type"]=="turn_complete":break
                    else:self.fail("No completed reply")
                    replies=[e["text"] for e in events if e["type"]=="verified_reply" or (e["type"]=="transcript" and e.get("who")=="agent")]
                    self.assertEqual(len(replies),1)
                    self.assertTrue(any(e["type"]=="audio" and e["data"]==native for e in events))
                    self.assertFalse(any(e["type"]=="audio" and e["data"]==unverified for e in events))
                    self.assertFalse(any(e["type"]=="verified_reply" for e in events))
                    return replies[0], [e for e in events if e["type"]=="state"][-1]
                first,_=await result();self.assertEqual(first,OPENING)
                async def speak():
                    await ws.send_json({"type":"activity_start"})
                    await ws.send_json({"type":"audio","data":native})
                    await ws.send_json({"type":"activity_end"})
                    return await result()
                text,s=await speak();self.assertIn("Richa",text);self.assertIn("What matters most",text)
                text,s=await speak();self.assertIn("groceries",text);self.assertIn("salaried",text)
                text,s=await speak();self.assertIn("after tax",text);self.assertNotIn("Are you salaried",text);self.assertEqual(s["profile"]["employment"],"salaried")
                text,s=await speak();self.assertIn("How old",text);self.assertEqual(s["profile"]["income"],130000)
                text,s=await speak();self.assertIn("Live+",text);self.assertIn("10%",text);self.assertEqual(s["recommendation"]["best_id"],"hsbc_liveplus")
                self.assertEqual(s["profile"]["focus"],["groceries","dining"])
                await ws.send_json({"type":"stop"});await ws.close()
        self.assertEqual(len(rendered),5)

