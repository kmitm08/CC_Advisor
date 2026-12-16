import unittest
from aiohttp import web, ClientSession
from aiohttp.test_utils import TestServer
from app import create_app
from routing import wants_end,declines_callback
from conversation import localized_discovery,OPENING
import recovery

class Student(unittest.IsolatedAsyncioTestCase):
    async def test_student(self):
        async def fake(req):
            ws=web.WebSocketResponse();await ws.prepare(req)
            main="tools" in (await ws.receive_json())["setup"]
            await ws.send_json({"setupComplete":{}})
            async for m in ws:
                rt=m.json().get("realtimeInput",{})
                if "activityStart" in rt or "audio" in rt:continue
                if "activityEnd" in rt:
                    await ws.send_json({"serverContent":{"inputTranscription":{"text":"अब मुझे कोई और मदद नहीं चाहिए।","finished":True}}})
                t=rt.get("text","")
                reply="What is your salary?" if main else t.split("REPLY: ")[-1]
                await ws.send_json({"serverContent":{"generationComplete":True,"turnComplete":not main or "Begin" in t,"outputTranscription":{"text":reply,"finished":True},"modelTurn":{"parts":[{"inlineData":{"data":"AAAAAA==","mimeType":"audio/pcm"}}]}}})
                if main:await ws.send_json({"serverContent":{"turnComplete":True}})
            return ws
        api=web.Application();api.router.add_get("/live",fake)
        async with TestServer(api) as upstream, TestServer(create_app(api_key="test",upstream_url=str(upstream.make_url("/live")))) as server, ClientSession() as client:
            for mode in ["Yes","No"]:
                async with client.ws_connect(server.make_url("/ws")) as ws:
                    async def turn(msg):
                        await ws.send_json(msg if isinstance(msg,dict) else {"type":"text","text":msg})
                        es=[]
                        while True:
                            e=await ws.receive_json(timeout=2);es.append(e)
                            if e["type"]=="turn_complete":break
                        text=[e["text"] for e in es if e.get("who")=="agent"]
                        self.assertEqual(len(text),1)
                        return text[0],[e for e in es if e["type"]=="state"][-1],es[-1]["end_call"]
                    greeting,_,_=await turn({"type":"start","demo_consent":True,"manual_turns":True,"first_name":"Richa"})
                    a,_,_=await turn("Cashback")
                    self.assertTrue(a.startswith(("Got it","Thanks","I see")),a)
                    a,state,_=await turn("I'm 21 and a student")
                    self.assertIn("stipend",a.lower(),(a,state["profile"]))
                    a,state,_=await turn(mode)
                    if mode=="Yes":
                        self.assertIn("monthly stipend",a)
                        a,state,_=await turn("15000")
                        self.assertEqual(state["profile"]["stipend_amount"],15000)
                    self.assertEqual(state["profile"]["stipend"],mode.lower())
                    self.assertNotIn("income",state["profile"])
                    self.assertNotIn("salary",a.lower())
                    self.assertNotIn("stipend?",a.lower())
