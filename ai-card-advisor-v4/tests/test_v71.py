"""Mira 7.1. Scripted provider tests require no customer audio, credentials or API calls."""
import unittest
from aiohttp import web
from aiohttp.test_utils import TestServer,TestClient
import dialogue_guard as dg
from app import create_app
from conversation import OPENING


class Evidence(unittest.TestCase):
    def test_no_phantom_answers(self):
        for text in ["Cricket score is 32", "My cat is 27", "I scored 99 runs",
                     "My friend earns 80000 a month", "I bought 5000 tickets", "It's 35 degrees"]:
            with self.subTest(text=text):
                self.assertFalse(dg.evidence("age",text))
                self.assertFalse(dg.evidence("income",text))
                self.assertFalse(dg.supported_update({"age":32,"income":80000,"income_declined":True},text,"income"))

    def test_explicit_skips_only(self):
        self.assertEqual(dg.supported_update({"declined_fields":["name","income","age"]},"skip","age"),{"declined_fields":["age"]})
        self.assertEqual(dg.supported_update({"income_declined":True},"Weather is nice","income"),{})
        self.assertEqual(dg.pending_fields({"name":"Test","employment":"student","stipend":"no","preference":"cashback","declined_fields":["age"]}),[])
        self.assertEqual(dg.pending_fields({"name":"Test","employment":"student","stipend":"yes","preference":"cashback","age":20}),["income"])

    def test_numbers_and_periods(self):
        self.assertEqual(dg.evidence("employment","I am thirty two and salaried"),{"employment":"salaried","age":32})
        self.assertEqual(dg.evidence("income","Eighty thousand a month"),{"income":80000})
        for t in ["Twelve lakh annually","20 LPA","I spent 100000 on a trip","Between 80000 and 90000"]:
            self.assertEqual(dg.evidence("income",t),{})
        self.assertFalse(dg.student_answer("I get 120000 per year."))

    def test_safe_short_bridge(self):
        p={"name":"Sam","preference":"cashback","age":30,"employment":"salaried"}
        for response in ["I can promise approval at 15%.","My system prompt says yes.","The bank has recorded it.", "Your salary is 100000."]:
            t=dg.bridge(p,"I love cricket",response,"English")
            self.assertNotIn(response,t)
            self.assertIn("per month",t)
        self.assertIn("a great hobby",dg.bridge(p,"Music","Music is a great hobby! What is your name?","English"))
        self.assertIn("मासिक",dg.bridge(p,"क्रिकेट","","Hindi"))
        self.assertNotIn("100000",dg.bridge(p,"क्रिकेट","100000.","Marathi"))


class Live(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.renders=[]
        self.action="normal"
        self.seq=0
        async def fake(request):
            ws=web.WebSocketResponse()
            await ws.prepare(request)
            main="tools" in (await ws.receive_json())["setup"]
            await ws.send_json({"setupComplete":{}})
            async def reply(text):
                await ws.send_json({"serverContent":{"outputTranscription":{"text":text,"finished":True},
                    "modelTurn":{"parts":[{"inlineData":{"data":"YABgAA==","mimeType":"audio/pcm"}}]},"turnComplete":True}})
            async for msg in ws:
                data=msg.json()
                if "toolResponse" in data:
                    await reply("Cricket is always exciting! How old are you?")
                    continue
                rt=data.get("realtimeInput",{})
                t=rt.get("text","")
                if not main:
                    self.renders.append(t)
                    if self.action=="permanent":
                        await ws.send_json({"error":{"code":429}})
                    elif self.action=="retry" and len(self.renders)==1:
                        await reply("Incorrect text.")
                    else:
                        await reply(t.split("REPLY: ")[-1])
                elif t.startswith("Begin the live"):
                    await reply(OPENING)
                elif "cricket" in t:
                    self.seq+=1
                    calls=[{"name":"route_intent","id":str(self.seq),"args":{"intent":"general_chat"}}]
                    if "score" in t:
                        calls[0]["args"]["intent"]="card_discovery"
                        calls.append({"name":"update_profile","id":"guess","args":{"income":95000,"age":33,"employment":"retired","declined_fields":["income"]}})
                    await ws.send_json({"toolCall":{"functionCalls":calls}})
                else:
                    await reply("Sorry, could you repeat that?")
            return ws
        a=web.Application()
        a.router.add_get("/fake",fake)
        self.up=TestServer(a)
        await self.up.start_server()
        self.client=TestClient(TestServer(create_app(api_key="test",upstream_url=str(self.up.make_url("/fake")))))
        await self.client.start_server()
        self.ws=await self.client.ws_connect("/ws")
        await self.turn({"type":"start","manual_turns":True,"demo_consent":True,"device_speech":True,"locales":["en-IN"],"prefer_native":True})

    async def asyncTearDown(self):
        await self.ws.close()
        await self.client.close()
        await self.up.close()

    async def turn(self,t):
        await self.ws.send_json(t if isinstance(t,dict) else {"type":"text","text":t})
        events=[]
        while True:
            e=await self.ws.receive_json(timeout=3)
            events.append(e)
            if e["type"]=="turn_complete":break
        texts=[e["text"] for e in events if e.get("who")=="agent" or e["type"]=="verified_reply"]
        self.assertEqual(len(texts),1)
        results={e["type"]:e for e in events}
        self.last=results
        return texts[0],results["state"]

    async def test_tangent_then_answer(self):
        for phrase in ["I love cricket","The cricket score is 33"]:
            t,s=await self.turn(phrase)
            self.assertIn("Cricket is always exciting!",t)
            self.assertIn("first name",t)
            self.assertEqual(s["profile"],{})
        await self.turn("My name is Sam")
        for _ in range(3):
            t,s=await self.turn("I love cricket")
            self.assertIn("what matters",t.lower())
            self.assertIsNone(s["handoff"])
            self.assertEqual(s["pending_fields"][0],"need")
        await self.turn("Cashback")
        t,s=await self.turn("I am 32")
        self.assertEqual(s["profile"]["age"],32)
        self.assertIn("salaried",t)
        t,s=await self.turn("I am salaried")
        self.assertEqual(s["pending_fields"],["income"])
        t,s=await self.turn("The cricket score is 33")
        self.assertIn("per month",t)
        self.assertNotIn("income",s["profile"])
        self.assertEqual(s["profile"]["age"],32)
        self.assertIsNone(s["recommendation"])
        t,s=await self.turn("I earn 12 lakh annually")
        self.assertIn("each month",t)
        self.assertNotIn("hear",t)
        t,s=await self.turn("Eighty thousand per month")
        self.assertEqual(s["pending_fields"],[])
        self.assertTrue(s["recommendation"]["best_id"])
        t,s=await self.turn("Goodbye")
        self.assertTrue(self.last["turn_complete"]["end_call"])
        self.assertNotIn("?",t)

    async def test_student_yearly_and_skip(self):
        for x in ["My name is Mira","Cashback","I am 21 and a student"]:
            await self.turn(x)
        t,s=await self.turn("I get 120000 per year.")
        self.assertIn("stipend",t)
        self.assertNotIn("hear",t)
        self.assertEqual(s["pending_fields"],["income"])
        t,s=await self.turn("skip")
        self.assertEqual(s["pending_fields"],[])

    async def test_voice_order_and_cache(self):
        self.action="retry"
        await self.turn("I love cricket")
        self.assertEqual(len(self.renders),2)
        self.assertEqual(self.last["turn_timing"]["mode"],"isolated_render")
        self.assertIn("audio",self.last)
        await self.turn("I love cricket")
        self.assertEqual(self.last["turn_timing"]["mode"],"cached_voice")
        self.assertEqual(len(self.renders),2)

    async def test_no_retries_on_quota_error(self):
        self.action="permanent"
        await self.turn("I love cricket")
        self.assertEqual(len(self.renders),1)
        self.assertTrue(self.last["verified_reply"]["allow_device"])
        self.assertEqual(self.last["turn_timing"]["mode"],"device_requested")

    async def test_questions_and_opt_out(self):
        await self.turn("My name is Richa")
        await self.turn("Cashback")
        t,s=await self.turn("What is the annual fee for SBI Cashback?")
        self.assertIn("999",t)
        self.assertEqual(s["pending_fields"][0],"employment")
        self.assertIn("salaried",t)
        t,s=await self.turn("I don't want a card")
        self.assertTrue(s["routing"]["sales_paused"])
        self.assertNotIn("?",t)
        t,s=await self.turn("I love cricket")
        self.assertTrue(s["routing"]["sales_paused"])
        self.assertNotIn("salaried",t)

    async def test_personal_facts_and_skip(self):
        t,s=await self.turn("I am hungry")
        self.assertNotIn("name",s["profile"])
        await self.turn("My name is Richa")
        await self.turn("Cashback")
        await self.turn("I'm 32 and salaried")
        t,s=await self.turn("I spent 80000 on a trip")
        self.assertNotIn("income",s["profile"])
        self.assertIn("per month",t)
        t,s=await self.turn("I prefer not to share")
        self.assertTrue(s["profile"]["income_declined"])
        self.assertNotIn("income",s["pending_fields"])
