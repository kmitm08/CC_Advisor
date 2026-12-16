"""Conversation policy applied to model-declared semantic intents.
No independent classifier, extra API call or real-time data source.
Only bounded labels are recorded; never user utterances/private reasoning.
"""
ROUTES = {
    "card_discovery": ("Card discovery", "Ask one focused question at a time. Capture a voluntary first name and approximate income (or explicit decline) before personalised recommendations. Evaluate must-haves first."),
    "card_faq": ("Product information", "Answer the actual question with verified rates, fees, thresholds and conditions. Links are supporting evidence only. Flag and offer an executive callback for any unresolved card detail."),
    "objection": ("Objection handling", "Acknowledge concern, answer with facts and compare trade-offs without pressure. If unresolved, flag it and offer an executive callback; allow no-card outcome."),
    "application_callback": ("Application or callback", "Only with explicit customer consent. Applications require a verified acquisition-ready matching card; executive callbacks do not require any selected card. Pending simulation needs UI confirmation."),
    "general_chat": ("General conversation", "Answer naturally using general knowledge; do not demand profile or pitch. Avoid claims needing current data."),
    "current_information": ("Live information unavailable", "Clearly say you cannot check live data here, e.g. current weather, news or market prices. Offer a general answer or a trusted source to check; never invent a current value."),
    "account_safety": ("Account safety", "Prioritize official issuer support for fraud or lost card. Do not ask for OTP, PIN, CVV, account credentials or real ID. No sales pitch."),
    "out_of_scope": ("Outside scope", "For harmful, high-stakes or far-outside-domain requests, set a courteous boundary and offer suitable help. No unsupported advice."),
    "opt_out": ("Sales paused", "Respect the refusal. Do not pitch, collect profile, recommend a card or prepare a lead. Casual chat may continue if wanted."),
    "unclear": ("Clarification needed", "Ask one short clarifying question; do not assume intent, translate uncertain speech as fact or capture details."),
}
OFF_TOPIC={"general_chat","current_information"}
CARD_REQUEST={"card_discovery","card_faq","application_callback"}
SALES_TOOLS={"update_profile","set_requirements","recommend_cards","prepare_followup","flag_unresolved"}

class ConversationPolicy:
    def __init__(self):
        self.sales_paused=False
        self.off_topic_streak=0
        self.latest=None
        self.sequence=0

    def route(self, intent, resume_sales=False):
        if not isinstance(intent,str) or intent not in ROUTES:
            raise ValueError("Select a recognized conversation intent.")
        if not isinstance(resume_sales,bool):
            raise ValueError("resume_sales must be boolean.")
        if intent=="opt_out":
            self.sales_paused=True
        elif resume_sales and intent in CARD_REQUEST:
            # Only the model's report of an explicit new customer request,
            # never a generic greeting, objection or acknowledgement.
            self.sales_paused=False
        self.off_topic_streak=self.off_topic_streak+1 if intent in OFF_TOPIC else 0
        redirect=(self.off_topic_streak==3 and not self.sales_paused)
        self.sequence+=1
        label, guidance=ROUTES[intent]
        self.latest={"sequence":self.sequence,"intent":intent,"label":label,
                     "guidance":guidance,"sales_paused":self.sales_paused,
                     "off_topic_streak":self.off_topic_streak,
                     "gentle_redirect":redirect,
                     "redirect_note":"After answering, if natural, offer to return to cards. Do not interrupt or pressure the customer." if redirect else "No automatic sales redirect.",
                     "live_external_data_available":False,
                     "classification":"model_declared_intent"}
        if self.sales_paused:
            self.latest["guidance"]+=" Sales remains paused until an explicit new card request; no profile collection or lead."
        return self.latest.copy()

    def guard(self, tool):
        if tool in SALES_TOOLS and self.latest is None:
            raise ValueError("Call route_intent first for the customer's substantive request.")
        if tool in SALES_TOOLS and self.sales_paused:
            raise ValueError("Customer opted out. Do not collect details, recommend or prepare a request until they explicitly reopen the card discussion.")
        if tool in SALES_TOOLS and self.latest and self.latest["intent"] in OFF_TOPIC|{"account_safety","out_of_scope","unclear"}:
            raise ValueError("Current intent is not a sales request. Answer or clarify first; reroute only when customer expresses a card-related intent.")
        if tool=="prepare_followup" and self.latest and self.latest["intent"]!="application_callback":
            raise ValueError("Only prepare a lead after an explicit application or callback request.")
