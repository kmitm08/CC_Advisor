"""Acceptance regression: direct answers, card coverage, no-match handoff, consent.
The mock-provider tests verify relay integration, not actual Gemini wording."""
import unittest, asyncio
from aiohttp import web, WSMsgType
from aiohttp.test_utils import TestServer, TestClient
from app import create_app, SessionState, SYSTEM
from engine import CARDS, PERSONAS, CATALOGUE, recommend, prepare_lead, product_answer, search_faq, find_products

def callback(card_id=None):
    a={"kind":"callback","alias":"Sam","preferred_slot":"weekend"}
    if card_id:a["card_id"]=card_id
    return a

class Acceptance(unittest.TestCase):
    def setUp(self): self.s=SessionState()
    def route(self,intent): return self.s.tool("route_intent",{"intent":intent},"route")
    def test_real_unlimited_options(self):
        for req in ("unlimited_domestic_lounge","unlimited_international_lounge","unlimited_global_lounge"):
            with self.subTest(req=req):
                r=recommend({"requirements":{"must_have":[req]}})
                self.assertEqual(r["status"],"recommended")
                expected={"hdfc_diners_black","hdfc_infinia","axis_magnus","icici_emeralde_metal","icici_times_black"}
                if req=="unlimited_international_lounge": expected.add("sbi_aurum")
                self.assertEqual({x["card"]["id"] for x in r["cards"] if x["shortlisted"]},expected)
    def test_premium_open_eligibility(self):
        r=recommend(PERSONAS["premium"])
        self.assertEqual(r["best_id"],"hdfc_diners_black")
        self.assertTrue(all(x["status"]=="matched" for x in r["cards"][0]["requirement_checks"]))
    def test_income_rule_excludes_magnus_diners(self):
        r=recommend({"age":35,"income":100000,"employment":"salaried","requirements":{"must_have":["unlimited_global_lounge"]}})
        self.assertNotIn("axis_magnus",[x["card"]["id"] for x in r["cards"] if x["shortlisted"]])
        self.assertNotIn("hdfc_diners_black",[x["card"]["id"] for x in r["cards"] if x["shortlisted"]])
        self.assertEqual(CARDS[r["best_id"]]["availability"],"invitation_only")
    def test_niyo_zero_forex_lifetime_free(self):
        r=recommend({"requirements":{"must_have":["zero_forex","lifetime_free"]}})
        self.assertEqual(r["best_id"],"niyo_yes")
    def test_fd_card(self):
        self.assertEqual(recommend({"requirements":{"must_have":["secured_card","zero_forex"]}})["best_id"],"niyo_sbm_fd")
    def test_fuel_card(self):
        self.assertEqual(recommend({"requirements":{"must_have":["fuel_rewards"]}})["best_id"],"axis_iocl_premium")
    def test_never_pitch_reference_products(self):
        for cid in ("amex_mrcc","amex_platinum_travel","amex_platinum_charge","axis_olympus"):
            r=recommend({"requirements":{"product_id":cid}})
            self.assertEqual(r["status"],"no_verified_match")
            self.assertFalse(any(x["shortlisted"] for x in r["cards"]))
            with self.assertRaises(ValueError):prepare_lead({"kind":"application","alias":"Sam","card_id":cid},{},r)
    def test_invitation_only_not_application_ready(self):
        with self.assertRaises(ValueError):prepare_lead({"kind":"application","alias":"Sam","card_id":"hdfc_infinia"},{},None)
    def test_citi_migration_direct_answer(self):
        self.assertEqual(find_products("Citi PremierMiles")[0]["id"],"axis_horizon")
        self.assertEqual(find_products("Citi Prestige")[0]["id"],"axis_olympus")
        f=search_faq("Citi migration")
        self.assertIn("Axis Bank",f["matches"][0]["answer"])
    def test_ambiguous_niyo_prompts_clarification(self):
        self.assertEqual(product_answer({"topic":"fees","product_query":"Niyo"},{} )["status"],"clarify")
    def test_product_alias_longer_variant(self):
        self.assertEqual(find_products("World Safari Plus")[0]["id"],"rbl_world_safari_plus")
    def test_direct_fees_answer(self):
        self.route("card_faq")
        ans=self.s.tool("answer_product",{"card_id":"hdfc_diners_black","topic":"fees"},"f")
        self.assertEqual(ans["status"],"answered")
        self.assertIn("₹10,000",ans["facts"]["fee_note"])
        self.assertIn("₹8 lakh",ans["facts"]["fee_note"])
        self.assertIsNone(self.s.handoff)
    def test_conflicting_rbl_fees_handoff(self):
        self.route("card_faq")
        ans=self.s.tool("answer_product",{"card_id":"rbl_shoprite","topic":"fees"},"f")
        self.assertEqual(ans["status"],"partial")
        self.assertIn("conflict",ans["facts"]["fee_note"])
        self.assertEqual(self.s.handoff["status"],"offered")
    def test_unknown_product_without_card_callback(self):
        self.route("card_faq")
        ans=self.s.tool("answer_product",{"product_query":"unknown unicorn card","topic":"fees"},"f")
        self.assertEqual(ans["status"],"unresolved")
        self.assertEqual(self.s.handoff["reason"],"product_not_covered")
        self.route("application_callback")
        r=self.s.tool("prepare_followup",callback(),"c")
        self.assertIsNone(r["request"]["card_id"])
        self.assertEqual(self.s.handoff["status"],"pending")
        self.assertIsNone(self.s.lead)
        c=self.s.decide(True)
        self.assertTrue(c["consent"])
        self.assertEqual(c["preferred_slot"],"weekend")
        self.assertEqual(self.s.handoff["status"],"confirmed")
    def test_no_match_escalates_automatically(self):
        self.route("card_discovery")
        self.s.tool("set_requirements",PERSONAS["gap"]["requirements"],"req")
        r=self.s.tool("recommend_cards",{},"r")
        self.assertEqual(r["status"],"no_verified_match")
        self.assertEqual(r["handoff"]["status"],"offered")
        self.route("application_callback")
        self.s.tool("prepare_followup",callback("sbi_cashback"),"c")
        self.assertIsNotNone(self.s.pending) # inquiry about card, not application
        self.assertFalse(self.s.decide(False)["consent"])
        self.assertEqual(self.s.handoff["status"],"declined")
    def test_no_match_resolves_on_explicit_revision(self):
        self.route("card_discovery")
        self.s.tool("set_requirements",{"must_have":["other"]},"1")
        self.s.tool("recommend_cards",{},"2")
        self.s.tool("set_requirements",{"must_have":["zero_forex"]},"3")
        self.s.tool("recommend_cards",{},"4")
        self.assertEqual(self.s.handoff["status"],"resolved")
    def test_unresolved_objection_and_decline(self):
        self.route("objection")
        self.s.tool("flag_unresolved",{"reason":"unresolved_objection"},"1")
        self.assertEqual(self.s.handoff["status"],"offered")
        self.s.tool("decline_handoff",{},"2")
        self.assertEqual(self.s.handoff["status"],"declined")
        self.assertIsNone(self.s.lead)
    def test_unresolved_offtopic_no_offer(self):
        self.route("general_chat")
        with self.assertRaises(ValueError):self.s.tool("flag_unresolved",{"reason":"unresolved_objection"},"1")
        self.assertIsNone(self.s.handoff)
    def test_opt_out_cancels_pending(self):
        self.route("application_callback")
        self.s.tool("prepare_followup",callback(),"x")
        self.route("opt_out")
        self.assertIsNone(self.s.pending)
        self.assertEqual(self.s.handoff["status"],"declined")
    def test_application_then_callback(self):
        self.route("application_callback")
        self.s.tool("prepare_followup",{"kind":"application","card_id":"sbi_cashback","alias":"Sam"},"a")
        self.assertEqual(self.s.decide(True)["kind"],"application")
        self.route("objection")
        self.s.tool("flag_unresolved",{"reason":"unresolved_objection"},"u")
        self.route("application_callback")
        self.s.tool("prepare_followup",callback(),"c")
        self.assertEqual(self.s.decide(True)["kind"],"callback")
        self.assertEqual(len(self.s.leads),2)
    def test_prompt_explicit_contract(self):
        for phrase in ("ANSWER-FIRST POLICY","MANDATORY HANDOFF","card_id OPTIONAL","Do not say 'check the bank'","actual UI confirmation"):
            self.assertIn(phrase,SYSTEM)

class Integration(unittest.IsolatedAsyncioTestCase):
    async def test_manual_demo_callback_and_application(self):
        async with TestClient(TestServer(create_app(api_key=""))) as client:
            body={"demo_consent":True,"persona":"gap","request":callback()}
            r=await client.post("/api/demo-followup",json=body); self.assertEqual(r.status,200)
            x=await r.json();self.assertEqual(x["status"],"awaiting_confirmation");self.assertIsNone(x["card_id"])
            r=await client.post("/api/demo-followup",json={**body,"confirm":True})
            x=await r.json();self.assertEqual(x["status"],"confirmed_simulation");self.assertTrue(x["consent"])
            body={"demo_consent":True,"persona":"digital","request":{"kind":"application","alias":"Sam","card_id":"sbi_cashback"}}
            x=await (await client.post("/api/demo-followup",json=body)).json()
            self.assertEqual(x["status"],"awaiting_confirmation")
            x=await (await client.post("/api/demo-followup",json={**body,"confirm":True})).json()
            self.assertEqual(x["kind"],"application");self.assertTrue(x["consent"])
    async def test_manual_demo_rejects_invalid(self):
        async with TestClient(TestServer(create_app(api_key=""))) as client:
            cases=[{"demo_consent":False,"request":callback()},
                   {"demo_consent":True,"request":{**callback(),"alias":"9876543210"}},
                   {"demo_consent":True,"request":{**callback(),"preferred_slot":"now"}},
                   {"demo_consent":True,"persona":"gap","request":{"kind":"application","card_id":"sbi_cashback","alias":"Sam"}},
                   {"demo_consent":True,"request":{"kind":"application","card_id":"amex_mrcc","alias":"Sam"}}]
            for body in cases:
                self.assertEqual((await client.post("/api/demo-followup",json=body)).status,400)
    async def test_live_ws_no_match_and_manual_callback(self):
        observed=[]
        async def fake(request):
            ws=web.WebSocketResponse();await ws.prepare(request);await ws.receive_json()
            await ws.send_json({"setupComplete":{}});await ws.receive_json()
            await ws.send_json({"toolCall":{"functionCalls":[
                {"id":"r","name":"route_intent","args":{"intent":"card_discovery"}},
                {"id":"q","name":"set_requirements","args":PERSONAS["gap"]["requirements"]},
                {"id":"m","name":"recommend_cards","args":{}}]}})
            async for msg in ws:
                if msg.type==WSMsgType.TEXT:observed.append(msg.json())
            return ws
        mock=web.Application();mock.router.add_get("/live",fake)
        async with TestServer(mock) as upstream:
            async with TestClient(TestServer(create_app(api_key="test",upstream_url=str(upstream.make_url("/live")),allow_legacy_protocol=True))) as client:
                ws=await client.ws_connect("/ws");await ws.send_json({"type":"start","demo_consent":True})
                while True:
                    e=await ws.receive_json(timeout=3)
                    if e["type"]=="state" and e.get("handoff"):break
                self.assertEqual(e["handoff"]["status"],"offered")
                await ws.send_json({"type":"request_followup","request":callback()})
                while True:
                    e=await ws.receive_json(timeout=3)
                    if e["type"]=="state" and e.get("pending"):break
                self.assertIsNone(e["pending"]["card_id"])
                self.assertEqual(e["handoff"]["status"],"pending")
                await ws.send_json({"type":"decision","approved":True})
                while True:
                    e=await ws.receive_json(timeout=3)
                    if e["type"]=="state" and e.get("lead"):break
                self.assertEqual(e["handoff"]["status"],"confirmed")
                self.assertEqual(e["lead"]["alias"],"Sam")
                await ws.send_json({"type":"stop"});await ws.close();await asyncio.sleep(.03)
                self.assertTrue(any("APPLICATION EVENT" in x.get("realtimeInput",{}).get("text","") for x in observed))

if __name__=="__main__": unittest.main()
