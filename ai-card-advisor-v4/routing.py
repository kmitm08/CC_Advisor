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

# Independent fallback for clear, common spoken/typed requests. It is deliberately
# conservative, not a replacement for model interpretation of nuanced dialogue.
import re
from languages import has_financial_claim, issuer_keys

def conversational_answer(text):
    t=text.casefold().replace("’","'")
    if re.search(r"आप(?:का|की) (?:काम|जॉब|भूमिका)|आप क्या करत|तुमचं काम काय|तुम्ही काय करता|aap kya (?:karti|karte)|aapka kaam",t):
        return "I'm Mira, your credit card advisor. My job is to understand what you need, help you compare suitable cards, and answer your questions."
    if re.search(r"(?:क्रेडिट कार्ड|कार्ड).{0,25}(?:क्यों|कशासाठी)|हम क्यों.{0,20}कार्ड|आपण.{0,20}कार्ड.{0,20}का",t):
        return "I'm here to help you find a credit card that suits you, but there's no pressure. We can talk about something else or stop whenever you like."
    if re.search(r"\b(?:what (?:is|s) your (?:job|role|purpose)|what do you do|who are you|what are you here for|what can you (?:do|help me with))\b",t):
        return "I'm Mira, your credit card advisor. My job is to understand what you need, help you compare suitable cards, and answer your questions."
    if re.search(r"\bwhy (?:are|do) we (?:discuss(?:ing)?|talk(?:ing)?)(?: about)? (?:credit )?cards?\b|\bwhy (?:are you|do you keep) (?:asking|talking)\b",t):
        return "I'm here to help you find a credit card that suits you, but there's no pressure. We can talk about something else or stop whenever you like."
    if re.fullmatch(r"\s*(?:hi|hello|hey|hi mira|hello mira|hey mira|how are you|how are you mira|good morning|good evening)[.!?, ]*",t):
        return "Hi! I'm doing well, thank you. How can I help you today?"
    return None

def infer_route(text,profile=None,last_offer=None):
    t=" ".join(text.casefold().replace("’","'").split())
    if not t:return None
    if wants_end(t):return "opt_out"
    if declines_callback(t):return "general_chat"
    if wants_executive(t) or wants_application(t):return "application_callback"
    if conversational_answer(t):return "general_chat"
    if re.search(r"कार्ड.{0,15}(?:खो गया|चोरी)|धोखाधड़ी|फ्रॉड|अनधिकृत लेनदेन|कार्ड हरवलं|फसवणूक",t):return "account_safety"
    if re.search(r"(?:कार्ड|मदद).{0,18}(?:नहीं चाहिए|नको)|रहने दो|छोड़ दीजिए|सोडून द्या",t):return "opt_out"
    if re.search(r"कॉलबैक|कॉल बैक|विशेषज्ञ से बात|कॉल करव|callback kar|अप्लाई करना|अर्ज करायचा|आवेदन करना",t):return "application_callback"
    if last_offer and re.fullmatch(r"(?:हाँ|हां|जी हाँ|जी|ठीक है|कर दीजिए|हो|होय|ठीक आहे|haan|han|theek hai)[.!। ]*",t):return "application_callback"
    if re.search(r"(?:फीस|शुल्क|fee).{0,25}(?:नहीं देना|नको|nahi dena)|बिना फीस|लाइफटाइम फ्री|मोफत कार्ड",t):return "objection"
    if re.search(r"(?:कार्ड|card).{0,35}(?:सुझा|चाहिए|पाहिजे|सुचवा|कोणतं|कौन सा)|(?:मुझे|मला|mujhe|mala).{0,50}(?:कैशबैक|कॅशबॅक|यात्रा|प्रवास|लाउंज|cashback|travel|card)|(?:अनलिमिटेड|अमर्यादित).{0,30}(?:लाउंज|lounge)",t):return "card_discovery"
    if re.search(r"फीस|शुल्क|क्रेडिट लिमिट|पात्रता|योग्यता|रिवॉर्ड|ब्याज|व्याज|लाउंज|फॉरेक्स|न्यूनतम देय|मिनिमम ड्यू|स्टेटमेंट|कितना कैशबैक|किती कॅशबॅक|কত ফি|கட்டணம்|ఫీజు|ಶುಲ್ಕ|ફી",t):return "card_faq"
    if re.search(r"\b(?:lost my card|stolen (?:card|credit card)|unauthori[sz]ed transaction|fraud(?:ulent)? (?:charge|transaction))\b",t):return "account_safety"
    if re.search(r"\b(?:leave it|stop selling|don't want (?:your help|any card|a card)|not interested in (?:any|a) card|no cards? please)\b",t):return "opt_out"
    if re.search(r"\b(?:arrange|schedule|book|request|want|need|prefer)\b.{0,35}\b(?:callback|call back|human|executive|specialist)\b",t) or re.search(r"\b(?:i want to apply|i'd like to apply|go ahead with (?:the )?application|apply for (?:it|this card)|start (?:the )?application)\b",t):return "application_callback"
    if last_offer and re.fullmatch(r"(?:yes(?: please)?|sure|okay(?: please)?|ok|go ahead|please do|apply)[.! ]*",t):return "application_callback"
    if re.search(r"\b(?:lifetime[ -]?free|no (?:annual|yearly|renewal|joining) fee|zero (?:annual|yearly|renewal|joining) fee|(?:don't|do not|won't) want to pay|too expensive|already have (?:a|this) card|can't afford)\b",t):return "objection"
    if re.search(r"\b(?:recommend|suggest|find|choose|pick)\b.{0,55}\b(?:card|option|alternative)s?\b|\b(?:which|what) (?:credit |travel |cashback )?card\b.{0,35}\b(?:best|suit|recommend|choose|good)\b|\b(?:better|other|another) (?:credit )?card\b|\bsuitable (?:credit )?card\b|\b(?:recommend|suggest) (?:something|one|one more|an alternative)\b",t):return "card_discovery"
    if re.search(r"\b(?:i (?:need|want|would like|am looking for)|looking for|need|want|require)\b.{0,55}\b(?:cashback|travel rewards|lounge access|credit card|low fees|miles|forex|grocery|groceries)\b|\bunlimited\b.{0,30}\blounge\b",t):return "card_discovery"
    if re.search(r"\b(?:fee|fees|rewards?|cashback|eligib(?:le|ility)|interest|minimum (?:amount )?due|credit limit|credit score|statement|billing|lounge|forex|annual|joining|waiver|approval|apr|charge|charges|credit card|card benefits|points|repayment|payment|cibil|due date)\b",t):return "card_faq"
    if re.search(r"\b(?:weather|current stock price|market price|latest news|today's news|today's temperature)\b",t):return "current_information"
    return None

def faq_topic(text):
    t=text.casefold()
    if re.search(r"क्रेडिट लिमिट|क्रेडिट मर्यादा|credit limit|लिमिट कितनी",t):return "eligibility","credit_limit"
    if re.search(r"पात्रता|योग्यता|आय कितनी|सैलरी कितनी|उत्पन्न किती",t):return "eligibility","general"
    if re.search(r"फीस|शुल्क|वार्षिक शुल्क|सालाना|जॉइनिंग|கட்டணம்|ఫీజు|ফি|ફી|ಶುಲ್ಕ",t):return "fees","waiver_threshold" if re.search(r"माफ|सूट|छूट",t) else "general"
    if re.search(r"लाउंज|लाऊंज",t):return "lounge","general"
    if re.search(r"विदेशी मुद्रा|फॉरेक्स",t):return "forex","general"
    if re.search(r"रिवॉर्ड|कैशबैक|कॅशबॅक|पॉइंट|माइल्स",t):return "rewards","general"
    if re.search(r"फायदे|लाभ|सुविधा",t):return "benefits","general"
    if re.search(r"\b(?:credit limit|eligible|eligibility|salary|income|age|approval|qualif(?:y|ication))\b",t):
        return "eligibility","credit_limit" if "credit limit" in t else "exact_income" if "income" in t or "salary" in t else "exact_age" if "age" in t else "general"
    if re.search(r"\b(?:annual|joining|waiver|fee|fees|renewal)\b",t):return "fees","waiver_threshold" if "waiv" in t else "general"
    if re.search(r"\b(?:lounge|priority pass)\b",t):return "lounge","guest_access" if "guest" in t else "general"
    if re.search(r"\b(?:forex|foreign currency|foreign exchange)\b",t):return "forex","general"
    if re.search(r"\b(?:rewards?|cashback|points|miles)\b",t):return "rewards","general"
    if re.search(r"\b(?:benefits|features)\b",t):return "benefits","general"
    if re.search(r"\b(?:available|availability)\b",t):return "availability","general"
    if re.search(r"\b(?:interest|apr)\b",t):return "exceptions","exact_apr"
    return None,None

def ordinary_native_safe(text):
    # Only general dialogue; never allow a missing tool call to authorize a pitch.
    return bool(text.strip() and not has_financial_claim(text) and not re.search(r"(?i)\b(?:cashback|lounge access|annual fee|joining fee|reward points|forex|hdfc|icici|idfc|sbi|axis|amex|american express|citi|niyo|rbl|hsbc|kotak|indusind|au bank|ixigo|credit limit|guaranteed|rupees|apply now|i recommend|i suggest|i.d recommend|i.d suggest|lifetime.free|no annual fee|interest rate)\b|[%₹]",text))

# A closing command is stronger than a sales objection or a pending offer.
GOODBYE="Understood. I'll stop here. Have a good day."
def wants_end(text):
    t=" ".join(text.casefold().replace("’","'").replace("़","").split()).strip(" .!?,।")
    if not t:return False
    if re.search(r"don't (?:end|stop|hang up)|do not (?:end|stop|hang up)|मत (?:काट|बंद|कर)|बंद मत|करू नका|बंद नको|mat (?:karo|kato|karna)",t):return False
    if re.search(r"\b(?:hang up|end (?:the |this |our )?(?:call|chat|conversation)|stop calling|leave me alone|goodbye|bye bye)\b|(?:कॉल|फोन|बातचीत|चैट).{0,10}(?:बंद|खत्म|काट|समाप्त|संपवा)|(?:call|phone|chat) (?:band|khatam|end|cut) kar",t):return True
    if re.search(r"मदद नहीं मिल|सहायता नहीं मिल|मदत मिळत नाही|madad nahi mil|help (?:with|on|for) |मदद नहीं (?:कर|की)|no help (?:so far|at all)",t):return False
    if re.fullmatch(r"(?:ok(?:ay)?[, ]+|please |जी )?(?:bye|stop|i'm done|i am done|that's (?:it|all)|no more help|nothing else|no thanks|no thank you|नहीं बस|नहीं बस इतना ही|बस|बस इतना ही|हो गया|बस हो गया|रहने दो|नहीं धन्यवाद|इतकंच|बस झाले|एवढंच|bas|bas itna hi|ho gaya)(?:[ ,.!।]+(?:thanks|thank you|धन्यवाद|शुक्रिया|mira|मीरा|please))*",t):return True
    return bool(re.search(
        r"(?:मदद|सहायता|हेल्प|सहयोग|जानकारी|हेल्प की|मदत|मदती|साहाय्य|माहिती|help|madad|madat|sahayata)(?: की| कि| का| ची|ची|की| ki| chi)?\s*(?:जरूरत|जरुरत|आवश्यकता|आवश्‍यकता|गरज|zarurat|jarurat|zaroorat|jaroorat|garaj)?\s*(?:अब |और |भी |बिल्कुल |बिलकुल )?(?:नहीं|नही|नइ|नको|नाही|नकोय|nahi|nahin|nhi|nako|nako aahe)"
        r"|(?:मुझे|मुझको|हमें|मला).{0,15}(?:और कुछ|कुछ और|कुछ भी|और कोई चीज|आणखी काही|अजून काही)\s*(?:नहीं|नही|नको|नाही)"
        r"|(?:मुझे|मुझको|हमें|मला).{0,10}(?:नहीं चाहिए|नही चाहिए|नको).{0,12}(?:मदद|सहायता|हेल्प|मदत)"
        r"|(?:aur kuch|kuch aur|kuch bhi|ajun kahi) (?:nahi|nahin|nhi|nako)"
        r"|(?:बस इतना ही|नहीं बस धन्यवाद|बस हो गया|इतना ही काफी है|एवढंच पुरे|नको धन्यवाद|और कोई सवाल नहीं|कोई और सवाल नहीं|मेरा काम हो गया|माझं काम झालं|बात नहीं करनी|बात नही करनी|बस कीजिए|बस करो|बस करिए)"
        r"|\b(?:i (?:don't|do not|dont) (?:need|want|require) (?:any |your |more |further |any more |any further )*(?:help|assistance|anything else)|no (?:more |further )?(?:help|assistance)(?: needed|required)?|that's all (?:i need|for now)|nothing else (?:thanks|needed)|we're done|no more questions)\b",t))

def wants_executive(text):
    t=text.casefold().replace("’","'")
    if re.search(r"\b(?:no|don't|do not|don't need|don't want|cancel|avoid)\b.{0,20}(?:call|agent|executive|specialist)|(?:कॉल|फोन|कॉलबैक).{0,12}(?:मत|नहीं|नको)|(?:nahi|nhi|mat) kar",t):return False
    return bool(re.search(r"\b(?:call me(?: back)?|call back please|callback please|(?:speak|talk|connect|transfer|arrange|request|schedule|book|want|need|prefer|ask).{0,36}(?:human|executive|specialist|agent|callback|call back|representative))\b|(?:कॉलबैक|कॉल बैक|कॉल करव|कॉल करिए|कॉल करा|फोन करा|कॉल कीजिए|प्रतिनिधि से|प्रतिनिधीशी|एग्जीक्यूटिव से|इंसान से|विशेषज्ञ से)|(?:agent|executive|human).{0,14}(?:baat|बात|बोल)|(?:call|callback) kar",t))
def wants_application(text):
    t=text.casefold().replace("’","'")
    if re.search(r"\b(?:can i|how|what|should|don't|do not|not|cancel|nahi|mat)\b|कैसे|क्या|नहीं|नको|कसा|कसे|\?",t):return False
    return bool(re.search(r"\b(?:apply now|apply for (?:it|this|the card)|i (?:want|would like) to apply|i'd like to apply|start (?:my |the |an )?application|apply kar(?:na|o| do))\b|अप्लाई कर|आवेदन (?:कर|शुरू)|अर्ज (?:कर|सुरू)",t))


def declines_callback(text):
    return bool(re.search(r"(?i)(?:no |do not |don't |don't want (?:a )?|do not need (?:a )?|cancel (?:the )?)(?:callback|call back|call me|calls?)\b|(?:कॉल|फोन|कॉलबैक|call back|callback|call).{0,12}(?:नहीं चाहिए|नको|मत कर|nahi chahiye|mat kar)",text.replace("’","'")))
