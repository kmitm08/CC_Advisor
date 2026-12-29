"""V3 acceptance tests prepared for the next QA pass."""
import unittest
from app import SessionState
from engine import CARDS, PERSONAS, recommend, normalize_requirements, check_requirements

class RoutingAndConstraints(unittest.TestCase):
    def setUp(self):
        self.s=SessionState()
    def route(self,intent,resume=False):
        return self.s.tool("route_intent",{"intent":intent,"resume_sales":resume},"route")
    def test_require_route(self):
        with self.assertRaises(ValueError):self.s.tool("recommend_cards",{},"r")
    def test_weather_not_live(self):
        r=self.route("current_information")
        self.assertFalse(r["live_external_data_available"])
        self.assertFalse(r["gentle_redirect"])
        self.assertIn("cannot check live data",r["guidance"])
        self.assertEqual(self.s.profile,{})
        with self.assertRaises(ValueError):self.s.tool("update_profile",{"age":30},"p")
    def test_small_talk_and_optional_redirect(self):
        self.assertFalse(self.route("general_chat")["gentle_redirect"])
        self.assertFalse(self.route("current_information")["gentle_redirect"])
        self.assertTrue(self.route("general_chat")["gentle_redirect"])
        self.assertFalse(self.route("general_chat")["gentle_redirect"])
        self.assertEqual(self.route("card_discovery")["off_topic_streak"],0)
    def test_opt_out_sticky_and_explicit_resume(self):
        self.route("card_discovery")
        self.s.tool("update_profile",PERSONAS["digital"],"p")
        self.route("application_callback")
        self.s.tool("prepare_followup",{"kind":"callback","card_id":"sbi_cashback","alias":"Demo","preferred_slot":"weekend"},"l")
        self.route("opt_out")
        self.assertIsNone(self.s.pending)
        self.assertTrue(self.route("general_chat")["sales_paused"])
        self.assertTrue(self.route("card_faq")["sales_paused"])
        with self.assertRaises(ValueError):self.s.tool("recommend_cards",{},"r")
        self.assertFalse(self.route("card_discovery",True)["sales_paused"])
        self.assertEqual(self.s.tool("recommend_cards",{},"r2")["status"],"recommended")
    def test_account_safety_blocks_sales(self):
        self.route("account_safety")
        with self.assertRaises(ValueError):self.s.tool("recommend_cards",{},"r")
    def test_impossible_gap_no_match(self):
        r=recommend(PERSONAS["gap"])
        self.assertEqual(r["status"],"no_verified_match")
        self.assertIsNone(r["best_id"])
        self.assertFalse(any(x["shortlisted"] for x in r["cards"]))
    def test_positive_known_requirement(self):
        r=recommend({"requirements":{"must_have":["zero_forex"]}})
        self.assertEqual(r["best_id"],"au_ixigo")
        self.assertEqual(r["cards"][0]["requirement_checks"][0]["status"],"matched")
    def test_unmapped_condition_blocks_pitches_and_leads(self):
        self.route("card_discovery")
        self.s.tool("set_requirements",{"must_have":["other"]},"m")
        self.assertEqual(self.s.tool("recommend_cards",{},"r")["status"],"no_verified_match")
        self.route("application_callback")
        with self.assertRaises(ValueError):self.s.tool("prepare_followup",{"kind":"application","alias":"Demo","card_id":"sbi_cashback"},"l")
    def test_ambiguous_fee_is_not_zero(self):
        r=check_requirements(CARDS["rbl_shoprite"],{"max_annual_fee":0})
        self.assertEqual(r[0]["status"],"unverified")
        r=check_requirements(CARDS["au_ixigo"],{"must_have":["lifetime_free"]})
        self.assertEqual(r[0]["status"],"unverified")
    def test_explicit_requirement_revision(self):
        self.route("card_discovery")
        self.s.tool("set_requirements",{"must_have":["unlimited_global_lounge","zero_forex"]},"m")
        self.assertEqual(self.s.tool("recommend_cards",{},"r")["status"],"no_verified_match")
        self.s.tool("set_requirements",{"must_have":["zero_forex"]},"m2")
        self.s.tool("update_profile",{"income_declined":True},"income")
        self.assertEqual(self.s.tool("recommend_cards",{},"r2")["best_id"],"au_ixigo")
    def test_invalid_requirement_rejected(self):
        with self.assertRaises(ValueError):normalize_requirements({"must_have":["not_a_feature"]})
        with self.assertRaises(ValueError):normalize_requirements({"max_annual_fee":-10})
    def test_no_lead_without_explicit_intent(self):
        self.route("card_discovery")
        with self.assertRaises(ValueError):self.s.tool("prepare_followup",{"kind":"application","alias":"Demo","card_id":"sbi_cashback"},"l")

if __name__=="__main__":unittest.main()
