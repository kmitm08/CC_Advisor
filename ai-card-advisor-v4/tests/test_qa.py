"""Deployment QA: data contract, edge cases, and scripted WebSocket integration.
Scripted provider replies exercise integration/policy, not Gemini language accuracy.
"""
import asyncio
import base64
import json
import os
import unittest
from urllib.parse import urlparse
from unittest.mock import patch
from aiohttp import web, WSMsgType, WSServerHandshakeError
from aiohttp.test_utils import TestClient, TestServer
from app import create_app, SessionState
from engine import CATALOGUE, CARDS, PERSONAS, calculate_rewards, recommend, redact

class DataQA(unittest.TestCase):
    def test_catalogue_referential_integrity(self):
        self.assertEqual(len(CARDS),33); self.assertEqual(len(CATALOGUE["faq"]),175)
        self.assertEqual(len(set(f["id"] for f in CATALOGUE["faq"])),175)
        for card in CARDS.values():
            self.assertIn(card["official_url"],[s["url"] for s in card["sources"]])
            for source in card["sources"]:
                url=urlparse(source["url"])
                self.assertEqual(url.scheme,"https"); self.assertTrue(url.netloc)
            self.assertTrue(card["fee_note"]); self.assertTrue(card["eligibility_note"])
        for f in CATALOGUE["faq"]:
            self.assertTrue(f["question"] and f["answer"] and f["keywords"])
            if "card_id" in f: self.assertIn(f["card_id"],CARDS)
    def test_all_four_personas(self):
        for k,expected in {"digital":"sbi_cashback","budget":"icici_amazon","travel":"au_ixigo","premium":"hdfc_diners_black","gap":None}.items():
            with self.subTest(k=k):
                self.assertEqual(recommend(PERSONAS[k])["best_id"],expected)
    def test_all_supported_calculators_zero_and_positive(self):
        for c in CARDS.values():
            rule=c.get("calculator")
            if not rule: continue
            with self.subTest(card=c["id"]):
                zero={k:0 for k in rule["buckets"]}
                self.assertEqual(calculate_rewards(c["id"],zero,prime=True)["monthly_reward"],0)
                positive={k:1000 for k in rule["buckets"]}
                self.assertGreater(calculate_rewards(c["id"],positive,prime=True)["monthly_reward"],0)
    def test_huge_integer_validation(self):
        with self.assertRaises(ValueError):calculate_rewards("sbi_cashback",{"online":10**400,"offline":0})
    def test_contextual_credentials(self):
        for secret in ("OTP is 123456","CVV: 287","PIN 1234","password=Secret123","test@example.com","ABCDE1234F"):
            with self.subTest(secret=secret): self.assertNotEqual(redact(secret),secret)
        self.assertEqual(redact("I spend 15000 on travel"),"I spend 15000 on travel")
    def test_callback_preserved_after_requirement_change(self):
        s=SessionState()
        s.tool("route_intent",{"intent":"application_callback"},"r")
        s.tool("prepare_followup",{"kind":"callback","card_id":"sbi_cashback","alias":"Demo","preferred_slot":"weekend"},"l")
        s.tool("route_intent",{"intent":"card_discovery"},"r2")
        s.tool("set_requirements",{"must_have":["hotel_loyalty"]},"req")
        s.tool("update_profile",{"income_declined":True},"income")
        self.assertIsNotNone(s.pending)
        self.assertEqual(s.tool("recommend_cards",{},"match")["status"],"recommended")
        self.assertTrue(s.decide(True)["consent"])

class DeploymentQA(unittest.IsolatedAsyncioTestCase):
    async def test_http_headers_and_assets(self):
        async with TestClient(TestServer(create_app(api_key=""))) as client:
            for path in ("/","/assets/app.js","/assets/styles.css","/assets/pcm-worklet.js","/health"):
                res=await client.get(path)
                self.assertEqual(res.status,200); self.assertIn("Content-Security-Policy",res.headers)
                self.assertEqual(res.headers["X-Content-Type-Options"],"nosniff")
                await res.read()
            res=await client.get("/api/catalogue"); self.assertEqual(res.headers["Cache-Control"],"no-store")
            body=await res.json();self.assertFalse(body["voice_configured"]);self.assertEqual(len(body["cards"]),33)
    async def test_bad_origin_rejected(self):
        async with TestClient(TestServer(create_app(api_key=""))) as client:
            for origin in ("null","https://evil.example","file://localhost","http://["):
                with self.subTest(origin=origin),self.assertRaises(WSServerHandshakeError) as cm:
                    await client.ws_connect("/ws",headers={"Origin":origin})
                self.assertEqual(cm.exception.status,403)
    async def test_malformed_calculator_requests(self):
        async with TestClient(TestServer(create_app(api_key=""))) as client:
            for body in ("null","[]","{","{\"card_id\":[]}",json.dumps({"card_id":"sbi_cashback","buckets":{"online":10**400,"offline":0}})):
                with self.subTest(body=body[:50]):
                    resp=await client.post("/api/calculate",data=body,headers={"Content-Type":"application/json"})
                    self.assertEqual(resp.status,400)
    async def test_public_catalogue_does_not_expose_key(self):
        async with TestClient(TestServer(create_app(api_key="QA-KEY-DO-NOT-EXPOSE",model="models/gemini-4-live"))) as client:
            for p in ("/","/api/catalogue","/assets/app.js"):
                response=await client.get(p);self.assertNotIn("QA-KEY-DO-NOT-EXPOSE",await response.text())
            cat=await (await client.get("/api/catalogue")).json()
            self.assertEqual(cat["model"],"gemini-4-live")
    async def test_no_consent_does_not_consume_quota(self):
        connections=[]
        async def fake(request):
            connections.append(1);ws=web.WebSocketResponse();await ws.prepare(request)
            await ws.receive_json();await ws.send_json({"setupComplete":{}})
            async for _ in ws:pass
            return ws
        provider=web.Application();provider.router.add_get("/live",fake)
        async with TestServer(provider) as upstream:
            with patch.dict(os.environ,{"MAX_DAILY_SESSIONS":"1","MAX_CONCURRENT_SESSIONS":"1"}):
                app=create_app(api_key="fake",upstream_url=str(upstream.make_url("/live")),allow_legacy_protocol=True)
            async with TestClient(TestServer(app)) as client:
                for body in ({"type":"start","demo_consent":False},[]):
                    ws=await client.ws_connect("/ws");await ws.send_json(body)
                    err=await ws.receive_json();self.assertEqual(err["type"],"error");await ws.close()
                self.assertEqual(connections,[])
                ws=await client.ws_connect("/ws");await ws.send_json({"type":"start","demo_consent":True})
                self.assertEqual((await ws.receive_json())["type"],"ready");await ws.send_json({"type":"stop"});await ws.close()
                await asyncio.sleep(.03)
                ws2=await client.ws_connect("/ws");await ws2.send_json({"type":"start","demo_consent":True})
                err=await ws2.receive_json();self.assertIn("allowance",err["message"]);await ws2.close()
                self.assertEqual(len(connections),1)
    async def test_provider_error_is_sanitized(self):
        async def fake(request):
            ws=web.WebSocketResponse();await ws.prepare(request);await ws.receive_json()
            await ws.send_json({"error":{"message":"PRIVATE-KEY in provider details"}});await ws.close();return ws
        provider=web.Application();provider.router.add_get("/live",fake)
        async with TestServer(provider) as upstream:
            async with TestClient(TestServer(create_app(api_key="PRIVATE-KEY",upstream_url=str(upstream.make_url("/live")),allow_legacy_protocol=True))) as client:
                ws=await client.ws_connect("/ws");await ws.send_json({"type":"start","demo_consent":True})
                result=await ws.receive_json();self.assertEqual(result["type"],"error");self.assertNotIn("PRIVATE-KEY",json.dumps(result));await ws.close()
    async def test_scripted_multiturn_and_audio_validation(self):
        observed=[]; seq=0
        async def fake(request):
            nonlocal seq
            ws=web.WebSocketResponse();await ws.prepare(request)
            setup=await ws.receive_json()
            self.assertEqual(setup["setup"]["model"],"models/gemini-4-live")
            self.assertEqual(len(setup["setup"]["tools"][0]["functionDeclarations"]),12)
            await ws.send_json({"setupComplete":{}})
            # Malformed upstream JSON must not break session.
            await ws.send_json([])
            async for msg in ws:
                if msg.type!=WSMsgType.TEXT:continue
                obj=msg.json();observed.append(obj)
                if "toolResponse" in obj:
                    await ws.send_json({"serverContent":{"turnComplete":True}})
                    continue
                rt=obj.get("realtimeInput",{});text=rt.get("text","")
                def call(name,args): 
                    nonlocal seq
                    seq+=1;return {"id":str(seq),"name":name,"args":args}
                if "Begin the live" in text:
                    await ws.send_json({"serverContent":{"outputTranscription":{"text":"Hello, I'm Mira. What benefits matter?","finished":True},"modelTurn":{"parts":[{"inlineData":{"mimeType":"audio/pcm;rate=24000","data":base64.b64encode(bytes(480)).decode()}}]},"turnComplete":True}})
                    continue
                if text=="Weather now?": calls=[call("route_intent",{"intent":"current_information"})]
                elif text=="Tell a joke":calls=[call("route_intent",{"intent":"general_chat"})]
                elif text=="Must have unlimited lounge and hotel status":
                    calls=[call("route_intent",{"intent":"card_discovery"}),call("set_requirements",{"must_have":["unlimited_international_lounge","hotel_loyalty"]}),call("update_profile",{"name":"Sam","income":310000,"age":35,"employment":"salaried"}),call("recommend_cards",{})]
                elif text=="Replace requirements with zero forex":
                    calls=[call("route_intent",{"intent":"card_discovery"}),call("set_requirements",{"must_have":["zero_forex"]}),call("recommend_cards",{})]
                elif text=="Schedule a callback":
                    calls=[call("route_intent",{"intent":"application_callback"}),call("prepare_followup",{"kind":"callback","card_id":"au_ixigo","alias":"Demo","preferred_slot":"weekend"})]
                elif text=="No more sales":
                    calls=[call("route_intent",{"intent":"opt_out"}),call("recommend_cards",{})]
                elif "OTP" in text: calls=[call("route_intent",{"intent":"account_safety"})]
                elif rt.get("audioStreamEnd"): 
                    await ws.send_json({"serverContent":{"interrupted":True}});continue
                else:continue
                await ws.send_json({"toolCall":{"functionCalls":calls}})
            return ws
        provider=web.Application();provider.router.add_get("/live",fake)
        async with TestServer(provider) as upstream:
            async with TestClient(TestServer(create_app(api_key="qa",upstream_url=str(upstream.make_url("/live")),allow_legacy_protocol=True))) as client:
                ws=await client.ws_connect("/ws");await ws.send_json({"type":"start","demo_consent":True,"language":"Marathi"})
                async def turn(text=None):
                    if text is not None: await ws.send_json({"type":"text","text":text})
                    events=[]
                    for _ in range(30):
                        e=await ws.receive_json(timeout=3);events.append(e)
                        if e["type"]=="turn_complete": return events
                    self.fail("Turn did not complete")
                def latest(events):return [e for e in events if e["type"]=="state"][-1]
                first=await turn();self.assertIn("audio",[x["type"] for x in first])
                weather=latest(await turn("Weather now?"));self.assertEqual(weather["routing"]["intent"],"current_information");self.assertEqual(weather["profile"],{})
                self.assertEqual(latest(await turn("Tell a joke"))["routing"]["off_topic_streak"],2)
                p=latest(await turn("Must have unlimited lounge and hotel status"))
                self.assertEqual(p["recommendation"]["status"],"recommended")
                p=latest(await turn("Replace requirements with zero forex"))
                self.assertEqual(p["recommendation"]["best_id"],"au_ixigo")
                p=latest(await turn("Schedule a callback"));self.assertEqual(p["pending"]["status"],"awaiting_confirmation")
                events=await turn("No more sales");p=latest(events)
                self.assertTrue(p["routing"]["sales_paused"]);self.assertIsNone(p["pending"]);self.assertIsNone(p["recommendation"])
                self.assertTrue(any(e["type"]=="tool" and e["ok"] is False for e in events))
                self.assertEqual(latest(await turn("OTP is 543210"))["routing"]["intent"],"account_safety")
                await ws.send_json({"type":"audio","data":"%%%"});await ws.send_json({"type":"audio","data":base64.b64encode(b"x").decode()})
                good=base64.b64encode(bytes(1280)).decode();await ws.send_json({"type":"audio","data":good})
                await ws.send_json({"type":"audio_end"})
                for _ in range(8):
                    if (await ws.receive_json(timeout=3))["type"]=="interrupted":break
                await ws.send_json({"type":"stop"});await ws.close();await asyncio.sleep(.03)
                audio=[x["realtimeInput"]["audio"] for x in observed if "audio" in x.get("realtimeInput",{})]
                self.assertEqual(audio,[{"data":good,"mimeType":"audio/pcm;rate=16000"}])
                self.assertNotIn("543210",json.dumps(observed))
                self.assertTrue(any("Marathi" in x.get("realtimeInput",{}).get("text","") for x in observed))
