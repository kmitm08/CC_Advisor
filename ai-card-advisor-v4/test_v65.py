"""Regression: multilingual speech, code switching, latency and factual guards."""
import base64
import unittest
from aiohttp import web,WSMsgType
from aiohttp.test_utils import TestClient,TestServer
from app import create_app
from conversation import localized_discovery,pitch,OPENING,recover_profile,product_reply
from engine import recommend,product_answer
from languages import detect_language,local_discovery_safe,translation_safe
from routing import infer_route

class MultilingualRegression(unittest.TestCase):
    def test_indic_scripts_and_switches(self):
        cases=[("मुझे कैशबैक चाहिए","Hindi"),("मला प्रवासासाठी कार्ड पाहिजे","Marathi"),("Mujhe cashback chahiye","Hinglish"),("தமிழ் பேசுங்கள்","Tamil"),("నాకు కార్డు కావాలి","Telugu"),("বাংলা বলুন","Bengali"),("ગુજરાતીમાં બોલો","Gujarati"),("ಕನ್ನಡದಲ್ಲಿ ಮಾತನಾಡಿ","Kannada"),("മലയാളത്തിൽ പറയൂ","Malayalam"),("ਪੰਜਾਬੀ ਵਿਚ ਗੱਲ ਕਰੋ","Punjabi"),("اردو میں بات کریں","Urdu"),("I want to speak in English","English")]
        for words,lang in cases:self.assertEqual(detect_language(words,"English"),lang,words)
        self.assertEqual(detect_language("32","Hindi"),"Hindi")
        self.assertEqual(detect_language("Can you tell me the annual fee?","Hindi"),"English")
    def test_safe_local_questions(self):
        self.assertTrue(local_discovery_safe("income","टैक्स के बाद आपकी मासिक आय कितनी है?","Hindi"))
        self.assertTrue(local_discovery_safe("age","तुमचं वय किती आहे?","Marathi"))
        self.assertTrue(local_discovery_safe("name","உங்கள் பெயர் என்ன?","Tamil"))
        self.assertFalse(local_discovery_safe("income","SBI कार्ड पर 5% कैशबैक। आपकी मासिक आय कितनी है?","Hindi"))
    def test_hindi_transcript_recovery(self):
        self.assertEqual(recover_profile("name","मेरा नाम रिचा है।"),{"name":"रिचा"})
        self.assertEqual(recover_profile("need","मुझे किराना और खाने पर कैशबैक चाहिए।")["focus"],["groceries","dining"])
        self.assertEqual(recover_profile("employment","मैं नौकरी करती हूँ।"),{"employment":"salaried"})
        self.assertEqual(recover_profile("income","लगभग 1.3 लाख रुपये महीना।")["income"],130000)
    def test_translation_numeric_and_product_guard(self):
        r=recommend({"preference":"cashback","name":"Richa","age":32,"employment":"salaried","income":130000})
        reference=pitch(r);hi,_=localized_discovery(reference,"Hindi")
        self.assertNotEqual(reference,hi)
        self.assertTrue(translation_safe(reference,hi,"Hindi"))
        self.assertFalse(translation_safe(reference,hi.replace("5%","10%"),"Hindi"))
        self.assertFalse(translation_safe(reference,hi.replace("CASHBACK SBI Card","HDFC Cashback Card"),"Hindi"))
        self.assertFalse(translation_safe(reference,hi.replace("अधिकतम",""),"Hindi"))
        self.assertEqual(infer_route("मुझे कोई अच्छा ट्रैवल कार्ड सुझाइए"),"card_discovery")
    def test_marathi_pitch_is_verified(self):
        r=recommend({"preference":"cashback","name":"Richa","age":32,"employment":"salaried","income":130000})
        ref=pitch(r);mr,_=localized_discovery(ref,"Marathi")
        self.assertTrue(translation_safe(ref,mr,"Marathi"))

class LocalLanguageRelay(unittest.IsolatedAsyncioTestCase):
    async def test_hindi_speech_and_english_switch_no_rerender(self):
        pcm=base64.b64encode(bytes(480)).decode()
        p={"name":"रिचा","preference":"cashback","employment":"salaried","income":130000,"age":32}
        hi,_=localized_discovery(pitch(recommend(p)),"Hindi")
        fee=product_reply(product_answer({"card_id":"sbi_cashback","topic":"fees"},p))
        utterances=iter([
            ("मेरा नाम रिचा है।","आपसे मिलकर अच्छा लगा, रिचा। आपके लिए क्या ज़रूरी है — कैशबैक, यात्रा के फायदे या कम फीस?"),
            ("मुझे कैशबैक चाहिए।","ठीक है। आपकी उम्र कितनी है और आप क्या काम करते हैं?"),
            ("मैं नौकरी करती हूँ।","ठीक है। टैक्स के बाद आपकी लगभग मासिक आय कितनी है?"),
            ("लगभग 1.3 लाख रुपये महीना।","ठीक है। आपकी उम्र कितनी है?"),
            ("मेरी उम्र 32 साल है।","धन्यवाद। "+hi),
            ("Can you tell me the annual fee?",fee),
            ("हिंदी में बात करो।","बिल्कुल, अब हम हिंदी में बात कर सकते हैं।"),
            ("आपका काम क्या है?","मैं मीरा हूँ। मैं आपको सही क्रेडिट कार्ड चुनने में मदद करती हूँ।")
        ])
        rendering=[];native_calls=0
        async def fake(request):
            nonlocal native_calls
            w=web.WebSocketResponse();await w.prepare(request);setup=await w.receive_json()
            separate="tools" not in setup["setup"]
            native_calls+=not separate
            await w.send_json({"setupComplete":{}})
            async def say(text):
                await w.send_json({"serverContent":{"outputTranscription":{"text":text,"finished":True},"modelTurn":{"parts":[{"inlineData":{"mimeType":"audio/pcm;rate=24000","data":pcm}}]},"turnComplete":True}})
            async for msg in w:
                if msg.type!=WSMsgType.TEXT:continue
                rt=msg.json().get("realtimeInput",{});text=rt.get("text","")
                if separate:
                    rendering.append(text)
                    await say(text.split("REPLY: ",1)[1]);continue
                if "Begin the live" in text:await say(localized_discovery(OPENING,"Hindi")[0]);continue
                if "activityEnd" in rt:
                    customer,reply=next(utterances)
                    await w.send_json({"serverContent":{"inputTranscription":{"text":customer,"finished":True}}})
                    await say(reply)
            return w
        app=web.Application();app.router.add_get("/live",fake)
        async with TestServer(app) as server:
            async with TestClient(TestServer(create_app(api_key="test",upstream_url=str(server.make_url("/live"))))) as client:
                ws=await client.ws_connect("/ws")
                await ws.send_json({"type":"start","demo_consent":True,"manual_turns":True,"language":"Hindi"})
                async def turn():
                    events=[]
                    for _ in range(60):
                        e=await ws.receive_json(timeout=4);events.append(e)
                        if e["type"]=="turn_complete":break
                    else:self.fail("No completed turn")
                    text=[e["text"] for e in events if e["type"]=="transcript" and e.get("who")=="agent"]
                    self.assertEqual(len(text),1)
                    self.assertTrue(any(e["type"]=="audio" for e in events))
                    self.assertFalse(any(e["type"]=="verified_reply" for e in events))
                    timing=[e for e in events if e["type"]=="turn_timing"][-1]
                    self.assertEqual(timing["render_ms"],0)
                    return text[0],[e for e in events if e["type"]=="state"][-1],timing
                async def speak():
                    await ws.send_json({"type":"activity_start"})
                    await ws.send_json({"type":"audio","data":pcm})
                    await ws.send_json({"type":"activity_end"})
                    return await turn()
                text,s,t=await turn();self.assertIn("नाम",text);self.assertEqual(t["language"],"Hindi")
                for _ in range(4):
                    text,s,t=await speak();self.assertEqual(t["language"],"Hindi")
                text,s,t=await speak();self.assertIn("SBI",text);self.assertEqual(s["recommendation"]["best_id"],"sbi_cashback");self.assertEqual(t["language"],"Hindi")
                text,s,t=await speak();self.assertIn("999",text);self.assertEqual(t["language"],"English")
                text,s,t=await speak();self.assertIn("हिंदी",text);self.assertEqual(t["language"],"Hindi")
                text,s,t=await speak();self.assertIn("मीरा",text)
                self.assertEqual(s["profile"]["name"],"रिचा");self.assertEqual(s["profile"]["income"],130000)
                await ws.send_json({"type":"stop"});await ws.close()
        self.assertEqual(native_calls,1)
        self.assertEqual(rendering,[])
