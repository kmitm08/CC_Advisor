import unittest
from aiohttp import web, ClientSession
from aiohttp.test_utils import TestServer
from app import create_app
from routing import wants_end,declines_callback
from conversation import localized_discovery,OPENING
import recovery

class Closing(unittest.IsolatedAsyncioTestCase):
    def test_boundaries(self):
        for t in ("मुझे और कोई मदद नहीं चाहिए।","अब मुझे आपकी सहायता की ज़रूरत नहीं है","मुझे और कुछ नहीं चाहिए","I don’t need any more help","मला आणखी मदतीची गरज नाही","मला आता मदत नको","mujhe aur madad nahi chahiye","I'm done","बस हो गया धन्यवाद"):
            self.assertTrue(wants_end(t),t)
        for t in ("No annual fee please","मुझे आपकी मदद नहीं मिल रही है","मुझे फीस नहीं देनी है","मुझे ये कार्ड नहीं चाहिए","I don't need help with fees, I want to apply","don't end the call","I don't want a callback","Thanks, how much is the fee?"):
            self.assertFalse(wants_end(t),t)
        self.assertTrue(declines_callback("I don't want a callback"))
        for lang in ("English","Hindi","Marathi","Hinglish"):
            self.assertIn("Aster Card Advisor",localized_discovery(OPENING,lang)[0])
    async def test_hindi_exit_pending_and_application(self):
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
                reply="आपकी उम्र कितनी है?" if main else t.split("REPLY: ")[-1]
                await ws.send_json({"serverContent":{"turnComplete":True,"outputTranscription":{"text":reply,"finished":True},"modelTurn":{"parts":[{"inlineData":{"data":"AAAAAA==","mimeType":"audio/pcm"}}]}}})
            return ws
        api=web.Application();api.router.add_get("/live",fake)
        async with TestServer(api) as upstream, TestServer(create_app(api_key="test",upstream_url=str(upstream.make_url("/live")))) as server, ClientSession() as client:
            for mode in ["slot","application","callback"]:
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
                    self.assertIn("Aster Card Advisor",greeting)
                    if mode=="application":
                        for text in ("Cashback","I am 32 and salaried","1.3 lakh per month","I want to apply for this card"):
                            _,s,done=await turn(text);self.assertFalse(done)
                        self.assertEqual(s["pending"]["kind"],"application")
                    else:
                        text,s,done=await turn("Please connect me to a human executive")
                        self.assertEqual(text,recovery.SLOT);self.assertFalse(done)
                        if mode=="callback":
                            _,s,_=await turn("Weekend")
                            self.assertEqual(s["pending"]["preferred_slot"],"weekend")
                    await ws.send_json({"type":"activity_start"})
                    await ws.send_json({"type":"audio","data":"AAAAAA=="})
                    text,s,done=await turn({"type":"activity_end"})
                    self.assertTrue(done);self.assertTrue(s["routing"]["sales_paused"])
                    self.assertIn("रुकती",text);self.assertNotIn("?",text)
                    self.assertIsNone(s["pending"]);self.assertFalse(s["leads"])
                    await ws.send_json({"type":"stop"})
