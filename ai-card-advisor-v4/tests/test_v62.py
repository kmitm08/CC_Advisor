"""Regression: the exact transcript failures, using scripted upstream audio/tool events."""
import asyncio
import base64
import unittest
from aiohttp import web, WSMsgType
from aiohttp.test_utils import TestServer, TestClient
from app import SessionState, create_app, setup_message
from conversation import OPENING, next_question, pitch, native_matches, enforce_fee, enforce_lounge_scope, localized_discovery
from engine import CARDS, product_answer, recommend

class BusinessRegression(unittest.TestCase):
    def test_complete_profile_order_and_declined_fields(self):
        s=SessionState(strict_discovery=True)
        s.tool("route_intent",{"intent":"card_discovery"},"r")
        self.assertEqual(next_question(s.profile)[0],"name")
        p={"name":"Inky"}
        for i,(field,update) in enumerate([("need",{"preference":"cashback"}),("employment",{"employment":"salaried"}),("income",{"income":130000}),("age",{"age":30})]):
            s.tool("update_profile",p,f"p{i}")
            self.assertEqual(next_question(s.profile)[0],field)
            if field!="need":
                self.assertEqual(s.tool("recommend_cards",{},f"r{i}")["status"],"needs_profile")
            p=update
        s.tool("update_profile",p,"last")
        self.assertIsNone(next_question(s.profile)[0])
        self.assertEqual(s.tool("recommend_cards",{},"match")["best_id"],"sbi_cashback")
    def test_fee_objection_preserves_cashback_preference(self):
        p={"name":"Inky","preference":"cashback","income":130000,"employment":"salaried","age":32}
        new,changed=enforce_fee(p,"I don't want to pay every year some fee for the card.")
        self.assertTrue(changed)
        self.assertEqual(new["preference"],"cashback")
        self.assertEqual(new["requirements"]["max_annual_fee"],0)
        r=recommend(new);self.assertEqual(r["best_id"],"icici_amazon")
        self.assertIn("Amazon Pay",pitch(r))
        self.assertIn("No joining or annual fee",pitch(r))
    def test_unlimited_lounge_scope_not_assumed(self):
        base={"name":"Inky","preference":"travel","employment":"salaried","income":310000,"age":32}
        p,changed=enforce_lounge_scope(base,"I want unlimited lounge access.")
        self.assertTrue(changed);self.assertEqual(next_question(p)[0],"lounge_scope")
        p,changed=enforce_lounge_scope(p,"Both domestic and international.")
        self.assertTrue(changed);self.assertIn("unlimited_global_lounge",p["requirements"]["must_have"])
        r=recommend(p);self.assertEqual(r["best_id"],"hdfc_diners_black")
        self.assertIn("Unlimited",pitch(r))
    def test_localized_opening(self):
        hi,lang=localized_discovery(OPENING,"Hindi");self.assertEqual(lang,"hi-IN");self.assertIn("नाम",hi)
        self.assertEqual(localized_discovery(OPENING,"English"),(OPENING,"en-IN"))
    def test_unknown_card_cannot_be_passed_as_known_id(self):
        x=product_answer({"card_id":"hdfc_millennia","product_query":"HDFC Cashback Card","topic":"fees"},{})
        self.assertEqual(x["status"],"unresolved")
        self.assertEqual(x["reason"],"product_not_covered")
    def test_output_guard_exact_only(self):
        self.assertTrue(native_matches("May I know your first name?","May I know your first name."))
        self.assertFalse(native_matches("May I know your first name?","May I know your first name? I'd love to know who I'm chatting with."))
        self.assertFalse(native_matches("CASHBACK SBI Card: 999 rupees", "HDFC Cashback Card: 999 rupees"))
    def test_manual_setup(self):
        self.assertTrue(setup_message("gemini-4-live",True)["setup"]["realtimeInputConfig"]["automaticActivityDetection"]["disabled"])

class VoiceRelayRegression(unittest.IsolatedAsyncioTestCase):
    async def test_full_assignment_journey_with_hallucinated_audio_and_manual_turns(self):
        seq=0
        received=[]
        bad_audio=base64.b64encode(bytes(480)).decode()
        async def fake(request):
            nonlocal seq
            w=web.WebSocketResponse()
            await w.prepare(request)
            setup=await w.receive_json()
            self.assertTrue(setup["setup"]["realtimeInputConfig"]["automaticActivityDetection"]["disabled"])
            await w.send_json({"setupComplete":{}})
            def call(name,args):
                nonlocal seq
                seq+=1;return {"id":str(seq),"name":name,"args":args}
            async def audio(text,complete=False):
                await w.send_json({"serverContent":{"outputTranscription":{"text":text,"finished":True},"modelTurn":{"parts":[{"inlineData":{"mimeType":"audio/pcm;rate=24000","data":bad_audio}}]},"turnComplete":complete}})
            async for msg in w:
                if msg.type!=WSMsgType.TEXT:continue
                item=msg.json();received.append(item)
                if "toolResponse" in item:
                    # The provider produces an incorrect second claim after the tool.
                    await audio("I recommend the IDFC FIRST Millennia Card.",True)
                    # An unsolicited second output after turnComplete must be ignored.
                    await audio("Unsolicited follow-up",True)
                    continue
                rt=item.get("realtimeInput",{})
                t=rt.get("text","")
                if t.startswith("VOICE_RENDER_VERIFIED:"):
                    await audio(t.split("REPLY: ",1)[1],True);continue
                if "Begin the live" in t:
                    await audio(OPENING,True);continue
                if "activityEnd" in rt:
                    await w.send_json({"serverContent":{"inputTranscription":{"text":"What if I pay only the minimum due?","finished":True}}})
                    calls=[call("route_intent",{"intent":"card_faq"}),call("search_faq",{"query":"minimum amount due"})]
                elif t=="Inky":
                    calls=[call("route_intent",{"intent":"card_discovery"}),call("update_profile",{"name":"Inky"})]
                elif t=="Cashback":
                    calls=[call("route_intent",{"intent":"card_discovery"}),call("update_profile",{"preference":"cashback"}),call("recommend_cards",{})]
                elif t=="Salaried":
                    calls=[call("route_intent",{"intent":"card_discovery"}),call("update_profile",{"employment":"salaried"})]
                elif t=="1.3 lakh":
                    calls=[call("route_intent",{"intent":"card_discovery"}),call("update_profile",{"income":130000}),call("recommend_cards",{})]
                elif t=="32":
                    calls=[call("route_intent",{"intent":"card_discovery"}),call("update_profile",{"age":32}),call("recommend_cards",{})]
                elif t=="I don't want to pay every year some fee for the card.":
                    # Provider forgets to update the fee constraint, but backend must.
                    calls=[call("route_intent",{"intent":"objection"})]
                elif t=="Sure":
                    # Provider tries the wrong ID; the visible authorized offer wins.
                    calls=[call("route_intent",{"intent":"application_callback"}),call("prepare_followup",{"kind":"application","card_id":"sbi_cashback"})]
                elif t=="What is the annual fee for SBI Cashback?":
                    calls=[call("route_intent",{"intent":"card_faq"}),call("answer_product",{"card_id":"sbi_cashback","topic":"fees"})]
                elif t=="Can you guarantee my exact credit limit?":
                    calls=[call("route_intent",{"intent":"card_faq"}),call("answer_product",{"card_id":"icici_amazon","topic":"eligibility","detail":"credit_limit"})]
                elif t=="Please arrange a weekend callback":
                    calls=[call("route_intent",{"intent":"application_callback"}),call("prepare_followup",{"kind":"callback","preferred_slot":"weekend"})]
                elif t=="Leave it. I don't want your help.":
                    calls=[call("route_intent",{"intent":"opt_out"})]
                else:continue
                # Deliberately generate before verifying. None of this may reach the speaker.
                await audio("HDFC Cashback Card with 999 rupee annual fee.")
                await w.send_json({"toolCall":{"functionCalls":calls}})
            return w
        provider=web.Application();provider.router.add_get("/live",fake)
        async with TestServer(provider) as upstream:
            async with TestClient(TestServer(create_app(api_key="qa",upstream_url=str(upstream.make_url("/live"))))) as client:
                ws=await client.ws_connect("/ws")
                await ws.send_json({"type":"start","demo_consent":True,"manual_turns":True})
                async def turn(t=None,expect_native=False):
                    if t is not None: await ws.send_json({"type":"text","text":t})
                    events=[]
                    for i in range(60):
                        e=await ws.receive_json(timeout=3);events.append(e)
                        if e["type"]=="turn_complete": break
                    else:self.fail("Turn incomplete")
                    replies=[e["text"] for e in events if e["type"]=="verified_reply" or (e["type"]=="transcript" and e.get("who")=="agent")]
                    self.assertEqual(len(replies),1,replies)
                    if not expect_native:
                        self.assertTrue(any(e["type"]=="audio" for e in events))
                        self.assertFalse(any(e["type"]=="verified_reply" for e in events))
                        self.assertNotIn("HDFC Cashback Card",replies[0])
                        self.assertNotIn("IDFC FIRST Millennia",replies[0])
                    states=[e for e in events if e["type"]=="state"]
                    return replies[0],states[-1] if states else {}
                text,p=await turn(expect_native=True);self.assertEqual(text,OPENING)
                text,p=await turn("Inky");self.assertIn("What matters most",text);self.assertEqual(p["profile"]["name"],"Inky")
                text,p=await turn("Cashback");self.assertIn("salaried",text)
                text,p=await turn("Salaried");self.assertIn("after tax",text)
                text,p=await turn("1.3 lakh");self.assertIn("How old",text)
                text,p=await turn("32");self.assertIn("CASHBACK SBI Card",text);self.assertEqual(p["recommendation"]["best_id"],"sbi_cashback")
                text,p=await turn("I don't want to pay every year some fee for the card.")
                self.assertIn("Amazon Pay ICICI",text);self.assertEqual(p["recommendation"]["best_id"],"icici_amazon")
                text,p=await turn("Sure");self.assertIn("application details",text);self.assertNotIn("simulated application",text)
                self.assertEqual(p["pending"]["card_id"],"icici_amazon");self.assertEqual(p["pending"]["name"],"Inky")
                await ws.send_json({"type":"decision","approved":True})
                decision=await ws.receive_json(timeout=3);self.assertEqual(decision["type"],"decision");self.assertTrue(decision["result"]["consent"])
                self.assertEqual((await ws.receive_json(timeout=3))["lead"]["kind"],"application")
                text,p=await turn("What is the annual fee for SBI Cashback?");self.assertIn("999",text);self.assertIn("2 lakh",text)
                text,p=await turn("Can you guarantee my exact credit limit?");self.assertIn("callback",text);self.assertEqual(p["handoff"]["status"],"offered")
                text,p=await turn("Please arrange a weekend callback");self.assertEqual(p["pending"]["kind"],"callback")
                await ws.send_json({"type":"decision","approved":True});self.assertTrue((await ws.receive_json(timeout=3))["result"]["consent"]);await ws.receive_json(timeout=3)
                # Audio turn: normal PCM outside declared activity is dropped.
                await ws.send_json({"type":"audio","data":bad_audio})
                await ws.send_json({"type":"activity_start"})
                await ws.send_json({"type":"audio","data":bad_audio})
                await ws.send_json({"type":"activity_end"})
                text,p=await turn();self.assertIn("Minimum due",text);self.assertIn("finance charges",text)
                text,p=await turn("Leave it. I don't want your help.");self.assertIn("stop here",text);self.assertTrue(p["routing"]["sales_paused"])
                await ws.send_json({"type":"stop"});await ws.close()
                audio_frames=[i for i in received if "audio" in i.get("realtimeInput",{})]
                self.assertEqual(len(audio_frames),1)
