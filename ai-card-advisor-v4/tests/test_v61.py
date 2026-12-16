import unittest
from app import SessionState, DECLARATIONS, SYSTEM
from engine import merge_profile, PERSONAS

class DiscoveryAndCapture(unittest.TestCase):
    def setUp(self):
        self.s=SessionState()
        self.s.tool("route_intent",{"intent":"card_discovery"},"route")
    def test_server_requires_income_before_personalised_pitch(self):
        self.s.tool("update_profile",{"name":"Sam","preference":"travel"},"p")
        self.s.tool("set_requirements",{"must_have":["unlimited_global_lounge"]},"req")
        r=self.s.tool("recommend_cards",{},"r")
        self.assertEqual(r["status"],"needs_profile")
        self.assertIsNone(self.s.recommendation)
        self.s.tool("update_profile",{"income":310000,"age":35,"employment":"salaried"},"p2")
        self.assertEqual(self.s.tool("recommend_cards",{},"r2")["status"],"recommended")
    def test_income_decline_is_respected(self):
        self.s.tool("update_profile",{"preference":"cashback","income_declined":True},"p")
        self.assertEqual(self.s.tool("recommend_cards",{},"r")["status"],"recommended")
        self.assertIsNone(self.s.profile.get("income"))
        self.s.tool("update_profile",{"income":50000},"p2")
        self.assertNotIn("income_declined",self.s.profile)
    def test_no_match_still_escalates_without_income(self):
        self.s.tool("set_requirements",{"must_have":["other"]},"req")
        self.assertEqual(self.s.tool("recommend_cards",{},"r")["status"],"no_verified_match")
        self.assertEqual(self.s.handoff["status"],"offered")
    def test_profile_name_is_reused_for_callback(self):
        self.s.tool("update_profile",{"name":"मीरा"},"p")
        self.s.tool("route_intent",{"intent":"application_callback"},"route2")
        self.s.tool("prepare_followup",{"kind":"callback","preferred_slot":"weekend"},"prep")
        self.assertEqual(self.s.pending["name"],"मीरा")
        self.assertIsNone(self.s.lead)
        self.assertEqual(self.s.decide(True)["name"],"मीरा")
    def test_name_only_does_not_erase_match(self):
        self.s.tool("update_profile",PERSONAS["digital"],"p")
        self.s.tool("recommend_cards",{},"r")
        previous=self.s.recommendation
        self.s.tool("update_profile",{"name":"Sam"},"p2")
        self.assertEqual(self.s.recommendation,previous)
        self.s.tool("route_intent",{"intent":"application_callback"},"route2")
        self.s.tool("prepare_followup",{"kind":"application","card_id":previous["best_id"]},"prep")
        self.assertEqual(self.s.pending["name"],"Sam")
        self.assertTrue(self.s.decide(True)["consent"])
    def test_name_rejects_contact_or_id_data(self):
        for value in ["1234567890","sam@example.com","ABCDE1234F",""]:
            with self.subTest(value=value),self.assertRaises(ValueError):
                merge_profile({},{"name":value})
    def test_voice_instructions_and_schema(self):
        self.assertIn("15–35 words",SYSTEM)
        self.assertIn("one question at a time",SYSTEM.lower())
        self.assertIn("May I know your first name?",SYSTEM)
        self.assertIn("after tax?",SYSTEM)
        d={x["name"]:x for x in DECLARATIONS}
        self.assertIn("name",d["update_profile"]["parameters"]["properties"])
        self.assertIn("income_declined",d["update_profile"]["parameters"]["properties"])
        self.assertEqual(d["prepare_followup"]["parameters"]["required"],["kind"])
