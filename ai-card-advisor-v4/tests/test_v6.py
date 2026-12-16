"""V6 adversarial regression checks, including tool omission and actual mocked relay."""
import unittest
from aiohttp import web
from aiohttp.test_utils import TestServer, TestClient
from app import SessionState, create_app
from engine import CARDS, recommend, find_products, product_answer, search_faq, prepare_lead
class V6Regressions(unittest.TestCase):
    def setUp(self): self.s=SessionState()
    def route(self,intent): self.s.tool("route_intent",{"intent":intent},"r")
    def test_unknown_named_card_not_substituted_by_issuer(self):
        self.assertEqual(find_products("Kotak Mahindra Bank White Reserve"),[])
        self.assertEqual(product_answer({"product_query":"Kotak Mahindra Bank White Reserve","topic":"fees"}, {})["status"],"unresolved")
    def test_citi_general_and_migrated_rewards(self):
        self.assertIn("migrated",product_answer({"product_query":"CitiBank","topic":"availability"}, {})["issuer_notice"])
        self.assertEqual(find_products("Citi Rewards")[0]["id"],"axis_rewards")
        a=product_answer({"product_query":"Citi Rewards","topic":"fees"},{});self.assertEqual(a["status"],"partial");self.assertEqual(a["facts"]["annual_fee_before_tax"],1000)
    def test_new_unlimited_global_vs_international(self):
        for req,desired in [("unlimited_global_lounge","icici_times_black"),("unlimited_international_lounge","sbi_aurum")]:
            r=recommend({"requirements":{"must_have":[req],"product_id":desired},"income":300000,"employment":"salaried"})
            self.assertEqual(r["best_id"],desired)
        r=recommend({"requirements":{"must_have":["unlimited_global_lounge"],"product_id":"sbi_aurum"}});self.assertEqual(r["status"],"no_verified_match")
    def test_paused_amex_reference(self):
        for cid in ["amex_platinum_reserve","amex_smartearn"]:
            self.assertEqual(recommend({"requirements":{"product_id":cid}})["status"],"no_verified_match")
            with self.assertRaises(ValueError):prepare_lead({"kind":"application","alias":"Sam","card_id":cid},{},None)
    def test_exact_unknown_income_or_offer(self):
        self.route("card_faq")
        a=self.s.tool("answer_product",{"card_id":"sbi_elite","topic":"eligibility","detail":"exact_income"},"a")
        self.assertEqual(a["status"],"partial");self.assertEqual(self.s.handoff["status"],"offered")
    def test_missed_faq_lookup_gate(self):
        self.route("card_faq")
        a=self.s.tool("search_faq",{"query":"flubbertastic xyz"},"a");self.assertFalse(a["matches"])
        self.assertEqual(self.s.finish_turn()["status"],"offered");self.assertIsNone(self.s.finish_turn())
    def test_missed_objection_tool_gate(self):
        self.route("objection")
        self.assertEqual(self.s.finish_turn()["reason"],"unresolved_objection")
        self.assertIsNone(self.s.pending);self.assertIsNone(self.s.lead)
    def test_answered_objection_not_escalated(self):
        self.route("objection")
        a=self.s.tool("search_faq",{"query":"fee waiver lifetime free"},"f");self.assertTrue(a["matches"])
        self.assertIsNone(self.s.finish_turn());self.assertIsNone(self.s.handoff)
    def test_ambiguous_product_can_clarify(self):
        self.route("card_faq");a=self.s.tool("answer_product",{"product_query":"Niyo","topic":"fees"},"a")
        self.assertEqual(a["status"],"clarify");self.assertIsNone(self.s.finish_turn())
    def test_decline_and_opt_out_no_book(self):
        self.route("objection");self.s.finish_turn();self.s.decline_handoff()
        self.route("opt_out");self.assertIsNone(self.s.finish_turn());self.assertIsNone(self.s.pending)
    def test_general_chat_no_handoff(self):
        self.route("general_chat");self.assertIsNone(self.s.finish_turn())
    def test_missing_faq_then_valid_product_answer(self):
        self.route("card_faq")
        self.s.tool("search_faq",{"query":"gobbledegook"},"f")
        self.s.tool("answer_product",{"card_id":"hdfc_diners_black","topic":"fees"},"a")
        self.assertIsNone(self.s.finish_turn())
class V6Integration(unittest.IsolatedAsyncioTestCase):
    async def test_end_turn_without_objection_evidence_opens_visible_handoff(self):
        async def fake(request):
            ws=web.WebSocketResponse();await ws.prepare(request);await ws.receive_json()
            await ws.send_json({"setupComplete":{}});await ws.receive_json()
            await ws.send_json({"toolCall":{"functionCalls":[{"id":"r","name":"route_intent","args":{"intent":"objection"}}]}})
            await ws.receive_json()
            await ws.send_json({"serverContent":{"turnComplete":True}})
            async for _ in ws:pass
            return ws
        mock=web.Application();mock.router.add_get("/live",fake)
        async with TestServer(mock) as provider:
            async with TestClient(TestServer(create_app(api_key="fake",upstream_url=str(provider.make_url("/live")),allow_legacy_protocol=True))) as client:
                ws=await client.ws_connect("/ws");await ws.send_json({"type":"start","demo_consent":True})
                for _ in range(12):
                    e=await ws.receive_json(timeout=3)
                    if e["type"]=="state" and e.get("handoff"):break
                self.assertEqual(e["handoff"]["reason"],"unresolved_objection");self.assertIsNone(e["pending"]);self.assertIsNone(e["lead"])
                await ws.send_json({"type":"request_followup","request":{"kind":"callback","alias":"Sam","preferred_slot":"weekend"}})
                for _ in range(12):
                    e=await ws.receive_json(timeout=3)
                    if e["type"]=="state" and e.get("pending"):break
                self.assertEqual(e["pending"]["alias"],"Sam");await ws.send_json({"type":"decision","approved":True})
                for _ in range(12):
                    e=await ws.receive_json(timeout=3)
                    if e["type"]=="state" and e.get("lead"):break
                self.assertTrue(e["lead"]["consent"]);self.assertEqual(e["lead"]["preferred_slot"],"weekend");await ws.close()
