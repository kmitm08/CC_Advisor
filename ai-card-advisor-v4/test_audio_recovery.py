import asyncio, unittest
from aiohttp import web, ClientSession
from aiohttp.test_utils import TestServer
from app import RENDER_LIMIT, render_verified_native
from conversation import recover_profile
class AudioRecovery(unittest.IsolatedAsyncioTestCase):
 async def test_late_hindi_audio(self):
    script="आपकी उम्र कितनी है और आप क्या काम करते हैं?"
    self.assertFalse(recover_profile("name","मुझे कैशबैक वाला कार्ड चाहिए।"))
    async def fake(req):
        ws=web.WebSocketResponse();await ws.prepare(req);await ws.receive_json()
        await ws.send_json({"setupComplete":{}});await ws.receive_json()
        await asyncio.sleep(1.6)
        await ws.send_json({"serverContent":{"generationComplete":True,"outputTranscription":{"text":script},"modelTurn":{"parts":[{"inlineData":{"data":"AAAAAA==","mimeType":"audio/pcm"}}]}}})
        return ws
    api=web.Application();api.router.add_get("/live",fake)
    async with TestServer(api) as server, ClientSession() as client:
        chunks,text=await render_verified_native(client,server.make_url("/live"),"test","mock",script,"Hindi",budget=RENDER_LIMIT)
        self.assertTrue(chunks);self.assertEqual(text,script)
