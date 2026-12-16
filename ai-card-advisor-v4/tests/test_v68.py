import unittest
from aiohttp import web,ClientSession
from aiohttp.test_utils import TestServer
from app import create_app,render_verified_native,speech_context
from conversation import OPENING

def audio(text,complete=True):
    return {"serverContent":{"turnComplete":complete,"outputTranscription":{"text":text,"finished":True},
             "modelTurn":{"parts":[{"inlineData":{"data":"AAAAAA==","mimeType":"audio/pcm"}}]}}}

class VoiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_error_codes(self):
        messages=iter([{"error":{"code":429}},audio("different words"),{"serverContent":{"turnComplete":True}}])
        async def fake(req):
            ws=web.WebSocketResponse()
            await ws.prepare(req)
            await ws.receive_json()
            await ws.send_json(next(messages))
            return ws
        a=web.Application();a.router.add_get("/live",fake)
        async with TestServer(a) as server,ClientSession() as http:
            for reason in ("provider_429","script_mismatch","missing_audio"):
                d={}
                chunks,_=await render_verified_native(http,server.make_url("/live"),"test","mock",OPENING,diagnostic=d)
                self.assertFalse(chunks);self.assertEqual(d["render_error"],reason)

    async def test_cached_replies_and_local_voice(self):
        count=0
        async def fake(req):
            nonlocal count
            ws=web.WebSocketResponse();await ws.prepare(req)
            main="tools" in (await ws.receive_json())["setup"]
            if not main:count+=1
            await ws.send_json({"setupComplete":{}})
            async for msg in ws:
                t=msg.json()["realtimeInput"]["text"]
                if not main:await ws.send_json(audio(t.split("REPLY: ")[1]))
                elif t.startswith("Begin the live"):
                    await ws.send_json(audio(OPENING,False))
                    await ws.send_json({"serverContent":{"turnComplete":True}})
                else:await ws.send_json(audio("I recommend HDFC Cashback Card with 50% cashback."))
            return ws
        a=web.Application();a.router.add_get("/live",fake)
        async with TestServer(a) as api,TestServer(create_app(api_key="test",upstream_url=str(api.make_url("/live")))) as server,ClientSession() as client:
            for device in (False,True):
                async with client.ws_connect(server.make_url("/ws")) as ws:
                    await ws.send_json(dict(type="start",manual_turns=True,demo_consent=True,device_speech=device,locales=["en-IN"]))
                    for i in range(13):
                        if i:await ws.send_json({"type":"text","text":"What is your job?"})
                        events=[]
                        while True:
                            e=await ws.receive_json(timeout=2);events.append(e)
                            if e["type"]=="turn_complete":break
                        mode=next(e["mode"] for e in events if e["type"]=="turn_timing")
                        self.assertNotIn("50%",str(events))
                        if not i:self.assertEqual(mode,"native_early")
                        elif device:
                            self.assertEqual(mode,"device_requested")
                            self.assertTrue(any(e.get("allow_device") for e in events))
                            self.assertFalse(any(e["type"]=="audio" for e in events))
                        else:self.assertEqual(mode,"isolated_render" if i==1 else "cached_voice")
                    await ws.send_json({"type":"stop"})
        self.assertEqual(count,1)

    def test_context(self):
        r={"cards":[{"details":"x"*8000}],"best_id":"sbi_cashback","status":"recommended","spoken_reply":"approved wording"}
        compact=speech_context("recommend_cards",r)
        self.assertNotIn("cards",compact);self.assertTrue(r["cards"])
        self.assertEqual(compact["spoken_reply"],r["spoken_reply"])
