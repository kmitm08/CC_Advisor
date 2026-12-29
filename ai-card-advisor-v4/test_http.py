import unittest
import asyncio
import base64
from aiohttp import web, WSMsgType
from aiohttp.test_utils import TestServer, TestClient
from app import create_app
from engine import PERSONAS

class HTTPTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_key_routes(self):
        async with TestClient(TestServer(create_app(api_key=""))) as client:
            self.assertEqual((await client.get("/")).status,200)
            cat=await (await client.get("/api/catalogue")).json()
            self.assertFalse(cat["voice_configured"]);self.assertEqual(len(cat["cards"]),33)
            p=await (await client.get("/api/preview/digital")).json()
            self.assertEqual(p["recommendation"]["best_id"],"sbi_cashback")
            self.assertEqual((await client.get("/api/preview/unknown")).status,404)
            ws=await client.ws_connect("/ws")
            err=await ws.receive_json();self.assertEqual(err["type"],"error");await ws.close()
    async def test_calculator_route(self):
        async with TestClient(TestServer(create_app(api_key=""))) as client:
            resp=await client.post("/api/calculate",json={"card_id":"axis_ace","buckets":{"gpay":10000,"partner":10000,"other":10000}})
            self.assertEqual((await resp.json())["monthly_reward"],650)
            resp=await client.post("/api/calculate",json={"card_id":"sbi_cashback","buckets":{"online":-1,"offline":0}})
            self.assertEqual(resp.status,400)
    async def test_live_relay_mock(self):
        observed=[]
        async def fake(request):
            self.assertEqual(request.query.get("key"),"test-key")
            ws=web.WebSocketResponse()
            await ws.prepare(request)
            setup=await ws.receive_json()
            self.assertEqual(setup["setup"]["model"],"models/gemini-4-live")
            await ws.send_json({"setupComplete":{}})
            greet=await ws.receive_json();self.assertIn("realtimeInput",greet)
            await ws.send_json({"serverContent":{"outputTranscription":{"text":"Hello from mock","finished":True},"modelTurn":{"parts":[{"inlineData":{"mimeType":"audio/pcm;rate=24000","data":base64.b64encode(bytes(480)).decode()}}]},"turnComplete":True}})
            calls=[{"id":"i","name":"route_intent","args":{"intent":"card_discovery"}},{"id":"p","name":"update_profile","args":PERSONAS["digital"]},{"id":"r","name":"recommend_cards","args":{}},{"id":"j","name":"route_intent","args":{"intent":"application_callback"}},{"id":"l","name":"prepare_followup","args":{"kind":"callback","card_id":"sbi_cashback","alias":"Demo User","preferred_slot":"weekend"}}]
            await ws.send_json({"toolCall":{"functionCalls":calls}})
            async for msg in ws:
                if msg.type!=WSMsgType.TEXT:break
                x=msg.json();observed.append(x)
                if "realtimeInput" in x and x["realtimeInput"].get("audio"):
                    await ws.send_json({"serverContent":{"interrupted":True}})
                if "realtimeInput" in x and "APPLICATION EVENT" in x["realtimeInput"].get("text",""):
                    await ws.send_json({"serverContent":{"outputTranscription":{"text":"Confirmed simulation","finished":True},"turnComplete":True}})
            return ws
        mock=web.Application();mock.router.add_get("/live",fake)
        async with TestServer(mock) as server:
            async with TestClient(TestServer(create_app(api_key="test-key",upstream_url=str(server.make_url("/live")),allow_legacy_protocol=True))) as client:
                ws=await client.ws_connect("/ws")
                await ws.send_json({"type":"start","demo_consent":True,"language":"English"})
                seen=[];pending=None
                for _ in range(30):
                    event=await ws.receive_json(timeout=3);seen.append(event["type"])
                    if event["type"]=="state" and event["pending"]:
                        pending=event["pending"];break
                self.assertIn("ready",seen);self.assertIn("audio",seen);self.assertIn("transcript",seen);self.assertIsNotNone(pending)
                await ws.send_json({"type":"audio","data":base64.b64encode(bytes(1280)).decode()})
                await ws.send_json({"type":"decision","approved":True})
                confirmed=None;interrupted=False
                for _ in range(10):
                    event=await ws.receive_json(timeout=3)
                    if event["type"]=="decision":confirmed=event["result"]
                    if event["type"]=="interrupted":interrupted=True
                    if confirmed and interrupted:break
                self.assertTrue(confirmed["consent"]);self.assertTrue(interrupted)
                await ws.send_json({"type":"stop"});await ws.close();await asyncio.sleep(.05)
                tool_responses=[x for x in observed if "toolResponse" in x]
                self.assertEqual(len(tool_responses),1)
                self.assertEqual(len(tool_responses[0]["toolResponse"]["functionResponses"]),5)

if __name__=="__main__":unittest.main()
