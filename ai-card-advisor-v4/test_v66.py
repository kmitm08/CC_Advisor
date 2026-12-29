import unittest,base64
from unittest.mock import patch
from aiohttp import web
from aiohttp.test_utils import TestServer,TestClient
from app import create_app
from conversation import recover_profile,localized_discovery
import recovery
class Recovery(unittest.IsolatedAsyncioTestCase):
    def test_paired(self):
        for text in ["I am 32 and salaried","मी ३२ वर्षांची आहे आणि नोकरी करते","मैं 32 साल की हूँ और नौकरी करती हूँ","Main 32 ki hoon aur salaried hoon"]:
            self.assertEqual(recover_profile("employment",text),{"age":32,"employment":"salaried"})
        self.assertNotIn("age",recover_profile("employment","Salaried with 20 years of experience"))
        for lang in ("Hindi","Marathi","Hinglish"):
            for prompt in recovery.PROMPTS:self.assertNotEqual(localized_discovery(prompt,lang)[0],prompt)
    async def test_late_input_timeout_silence_and_slot(self):
        pcm=base64.b64encode(bytes(480)).decode()
        turns=iter(["My name is Richa","Cashback","32 and salaried"])
        async def fake(req):
            w=web.WebSocketResponse();await w.prepare(req)
            setup=(await w.receive_json())["setup"]
            await w.send_json({"setupComplete":{}})
            async for m in w:
                rt=m.json().get("realtimeInput",{})
                if "activityEnd" in rt:
                    text=next(turns)
                    if text.startswith("My"):await w.send_json({"serverContent":{"turnComplete":True}})
                    await w.send_json({"serverContent":{"inputTranscription":{"text":text,"finished":True}}})
                    if text.startswith("32"):await w.send_json({"serverContent":{"turnComplete":True}})
                if "text" in rt:
                    if "tools" in setup:await w.send_json({"serverContent":{"turnComplete":True}})
                    else:
                        reply=rt["text"].split("REPLY: ")[-1]
                        await w.send_json({"serverContent":{"turnComplete":True,"outputTranscription":{"text":reply},"modelTurn":{"parts":[{"inlineData":{"data":pcm,"mimeType":"audio/pcm"}}]}}})
            return w
        api=web.Application();api.router.add_get("/live",fake)
        async with TestServer(api) as server,TestClient(TestServer(create_app(api_key="test",upstream_url=str(server.make_url("/live"))))) as client:
            ws=await client.ws_connect("/ws")
            async def get(*items):
                for msg in items:await ws.send_json(msg)
                events=[]
                while True:
                    e=await ws.receive_json(timeout=2);events.append(e)
                    if e["type"]=="turn_complete":break
                self.assertTrue(any(e["type"]=="audio" for e in events))
                return {e["type"] if e["type"]!="transcript" else e["who"]:e for e in events}
            async def voice():return await get({"type":"activity_start"},{"type":"audio","data":pcm},{"type":"activity_end"})
            with patch("app.TURN_LIMIT",.15):
                await get({"type":"start","demo_consent":True,"manual_turns":True})
                r=await voice();self.assertIn("Richa",r["customer"]["text"]);self.assertEqual(r["state"]["profile"]["name"],"Richa")
                r=await voice();self.assertTrue(r["turn_timing"]["timeout"]);self.assertIn("age",r["agent"]["text"])
                r=await voice();self.assertEqual(r["state"]["profile"]["age"],32)
                r=await get({"type":"idle"});self.assertEqual(r["agent"]["text"],recovery.REPEAT)
                r=await get({"type":"idle"});self.assertEqual(r["agent"]["text"],recovery.SLOT);self.assertTrue(r["turn_complete"]["pause_idle"])
                r=await get({"type":"text","text":"Weekend"});self.assertEqual(r["state"]["pending"]["preferred_slot"],"weekend")
                self.assertFalse(r["state"]["leads"])
            await ws.close()
