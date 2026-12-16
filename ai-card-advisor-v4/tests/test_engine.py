import unittest
from urllib.parse import urlparse
from engine import CARDS, CATALOGUE, PERSONAS, calculate_rewards, recommend, merge_profile, search_faq, eligibility, prepare_lead, redact, source_status
from app import SessionState, setup_message, DECLARATIONS, Limits

class EngineTests(unittest.TestCase):
    def test_source_coverage(self):
        self.assertEqual(len(CARDS),33);self.assertEqual(len({c["bank"] for c in CARDS.values()}),14)
        self.assertEqual(len(CATALOGUE["faq"]),175)
        for c in CARDS.values():
            self.assertTrue(c["sources"]);self.assertEqual(urlparse(c["official_url"]).scheme,"https")
            self.assertTrue(c["eligibility_note"]);self.assertTrue(c["caveats"])
    def test_sbi_separate_caps(self):
        r=calculate_rewards("sbi_cashback",{"online":90000,"offline":300000})
        self.assertEqual(r["monthly_reward"],4000);self.assertTrue(r["reward_cap_hit"])
        self.assertEqual(r["annual_reward"],48000);self.assertEqual(r["renewal_fee"],999)
    def test_hdfc_separate_caps(self):
        r=calculate_rewards("hdfc_millennia",{"partner":30000,"other":150000})
        self.assertEqual(r["monthly_reward"],2000);self.assertIn("CashPoints",r["unit"])
    def test_axis_combined_cap(self):
        r=calculate_rewards("axis_ace",{"gpay":10000,"partner":10000,"other":10000})
        self.assertEqual(r["monthly_reward"],650);self.assertTrue(r["reward_cap_hit"])
    def test_hsbc_current_cap(self):
        r=calculate_rewards("hsbc_liveplus",{"accelerated":20000,"other":10000})
        self.assertEqual(r["monthly_reward"],1350);self.assertIn("2026",r["as_of"])
    def test_prime(self):
        b={"amazon":10000,"partner":1000,"other":1000}
        self.assertEqual(calculate_rewards("icici_amazon",b)["status"],"needs_information")
        self.assertEqual(calculate_rewards("icici_amazon",b,True)["monthly_reward"],530)
        self.assertEqual(calculate_rewards("icici_amazon",b,False)["monthly_reward"],330)
    def test_no_implicit_waiver_and_explicit_waiver(self):
        b={"online":90000,"offline":0}
        self.assertEqual(calculate_rewards("sbi_cashback",b)["renewal_fee"],999)
        self.assertEqual(calculate_rewards("sbi_cashback",b,qualified_annual_spend=200000)["renewal_fee"],0)
        self.assertEqual(calculate_rewards("hsbc_liveplus",{"accelerated":100,"other":0},qualified_annual_spend=200000)["renewal_fee"],999)
    def test_partial_and_unknown(self):
        self.assertEqual(calculate_rewards("sbi_cashback",{"online":100})["status"],"needs_information")
        self.assertEqual(calculate_rewards("rbl_shoprite",{})["status"],"unsupported")
        with self.assertRaises(ValueError):calculate_rewards("unknown",{})
    def test_bad_amounts(self):
        for x in (-1,float("inf"),float("nan"),True,"300"):
            with self.subTest(x=x),self.assertRaises(ValueError):calculate_rewards("sbi_cashback",{"online":x,"offline":0})
    def test_personas(self):
        for persona,card in [("digital","sbi_cashback"),("travel","au_ixigo"),("budget","icici_amazon")]:
            with self.subTest(persona=persona):self.assertEqual(recommend(PERSONAS[persona])["best_id"],card)
    def test_no_guessing(self):
        self.assertEqual(recommend({"age":29})["status"],"needs_information")
        self.assertEqual(recommend({"preference":"upi"})["best_id"],"indusind_rupay")
    def test_explicit_zero(self):
        p={**PERSONAS["budget"],"spend":dict.fromkeys(("online","groceries","dining","travel","other","utility"),0)}
        self.assertEqual(recommend(p)["status"],"no_match")
    def test_underage(self):
        self.assertEqual(recommend({**PERSONAS["digital"],"age":17})["status"],"no_match")
    def test_eligibility_unknown(self):
        self.assertEqual(eligibility(CARDS["sbi_cashback"],{"age":30,"income":35000})["status"],"unknown")
        self.assertEqual(eligibility(CARDS["au_ixigo"],{"age":20,"employment":"salaried"})["status"],"not_eligible")
    def test_no_fee_preference(self):
        p={**PERSONAS["digital"],"preference":"no_fee"}
        r=recommend(p);self.assertNotIn("au_ixigo",[x["card"]["id"] for x in r["cards"] if x["shortlisted"]])
        self.assertTrue(all(x["card"]["fee"]==0 and x["card"]["joining_fee"]==0 for x in r["cards"] if x["shortlisted"]))
    def test_partial_merge(self):
        p=merge_profile({"spend":{"online":100}},{"spend":{"other":0},"age":30})
        self.assertEqual(p["spend"],{"online":100,"other":0})
    def test_invalid_numbers(self):
        for x in (-1,float("inf"),float("nan"),True,"300"):
            with self.subTest(x=x),self.assertRaises(ValueError):merge_profile({},{"income":x})
    def test_recommendation_changes(self):
        p={**PERSONAS["digital"],"spend":{"online":0,"groceries":20000,"dining":5000,"travel":0,"other":0}}
        self.assertEqual(recommend(p)["best_id"],"hsbc_liveplus")
    def test_faq(self):
        self.assertEqual(search_faq("cashback rewards monthly cap")["matches"][0]["id"],"rewards")
        self.assertEqual(search_faq("unicorn dinosaurs")["matches"],[])
        self.assertEqual(search_faq("lost card stolen fraud")["matches"][0]["id"],"security")
        self.assertEqual(search_faq("SBI Card fees waiver","sbi_cashback")["matches"][0]["id"],"sbi_cashback_fees")
    def test_source_conflict(self):
        c=source_status(CARDS["rbl_shoprite"]); self.assertEqual(c["verification"],"dated_official_source_snapshot")
        self.assertIn("conflict",c["card"]["fee_note"]);self.assertIsNone(c["card"]["fee"])
    def test_consent(self):
        s=SessionState();s.tool("route_intent",{"intent":"card_discovery"},"route1");s.tool("update_profile",PERSONAS["digital"],"1");s.tool("recommend_cards",{},"2");s.tool("route_intent",{"intent":"application_callback"},"route2")
        args={"kind":"callback","card_id":"sbi_cashback","alias":"Demo User","preferred_slot":"weekend"}
        r=s.tool("prepare_followup",args,"3");self.assertEqual(r["status"],"awaiting_confirmation");self.assertIsNone(s.lead)
        declined=s.decide(False);self.assertFalse(declined["consent"]);self.assertIsNone(s.lead)
        s.tool("prepare_followup",args,"4");confirmed=s.decide(True);self.assertTrue(confirmed["consent"])
        with self.assertRaises(ValueError):s.tool("prepare_followup",args,"5")
    def test_confirmation_without_pending(self):
        with self.assertRaises(ValueError):SessionState().decide(True)
    def test_pending_cancelled_by_profile_change(self):
        s=SessionState();s.tool("route_intent",{"intent":"card_discovery"},"route1");s.tool("update_profile",PERSONAS["digital"],"1");s.tool("route_intent",{"intent":"application_callback"},"route2")
        s.tool("prepare_followup",{"kind":"application","card_id":"sbi_cashback","alias":"Demo User"},"2")
        s.tool("route_intent",{"intent":"card_discovery"},"route3");s.tool("update_profile",{"income":29000},"3");self.assertIsNone(s.pending)
    def test_reject_contact_details(self):
        with self.assertRaises(ValueError):prepare_lead({"kind":"callback","card_id":"sbi_cashback","alias":"9876543210","preferred_slot":"weekend"},PERSONAS["digital"],None)
        self.assertIn("[redacted number]",redact("call 9876543210"))
    def test_invalid_followup(self):
        with self.assertRaises(ValueError):prepare_lead({"kind":"application","card_id":"au_ixigo","alias":"Demo User"},{"age":17},None)
    def test_limits(self):
        l=Limits(2,1);self.assertIsNone(l.acquire("a"));self.assertIsNotNone(l.acquire("b"));l.release();self.assertIsNone(l.acquire("b"));l.release();self.assertIsNotNone(l.acquire("c"))
    def test_setup_schema(self):
        s=setup_message("gemini-4-live")["setup"];self.assertEqual(s["model"],"models/gemini-4-live");self.assertEqual(s["generationConfig"]["responseModalities"],["AUDIO"]);self.assertEqual(len(s["tools"][0]["functionDeclarations"]),12)
        self.assertIn("casual conversation",s["systemInstruction"]["parts"][0]["text"])

if __name__=="__main__":unittest.main()
