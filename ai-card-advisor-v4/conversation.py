"""Deterministic business replies and profile progression for the voice relay.

Gemini interprets conversation and calls tools. Business speech is accepted only
when it matches the authoritative reply. The browser can voice a verified script
if the native audio transcript does not match. Never play an ungrounded pitch.
"""
import re
import unicodedata
from engine import CARDS, recommend, merge_profile

OPENING = "Hi, I'm Mira. I'm here to help you find a credit card that suits your needs. May I know your first name?"
CALLBACK = "Would you like me to arrange a callback with a card specialist?"
QUESTIONS = {
    "name": "May I know your first name?",
    "need": "Nice to meet you! What matters most to you — cashback, travel rewards, low fees, or something else?",
    "employment": "Got it. Are you salaried, self-employed, a student, or retired?",
    "income": "Thanks. Roughly how much do you earn per month after tax?",
    "age": "Perfect, thank you. How old are you?",
    "travel_focus": "For your travels, what matters most — airline miles, airport lounges, hotel benefits, or saving on overseas spending?",
}
# A refusal is not a negative response — never force the customer to disclose.
def next_question(profile):
    declined=set(profile.get("declined_fields",[]))
    for field in ("name","need","employment","income","age"):
        if field in declined or (field=="income" and profile.get("income_declined")): continue
        if field=="need":
            req=profile.get("requirements",{})
            if profile.get("preference") or profile.get("spend") or req.get("must_have") or req.get("product_id") or req.get("issuer") or "max_annual_fee" in req: continue
        elif field=="age" and profile.get("age_range"): continue
        elif profile.get(field) is not None: continue
        return field, QUESTIONS[field]
    if profile.get("lounge_scope_pending"): return "lounge_scope","Do you need unlimited lounge access in India, internationally, or both?"
    if profile.get("preference")=="travel" and not profile.get("travel_focus") and not profile.get("requirements",{}).get("must_have"):
        return "travel_focus",QUESTIONS["travel_focus"]
    return None,None

def recover_profile(field,text):
    """Conservative transcript recovery for the expected discovery answer.
    Do not require a model tool call for an unmistakable answer. Never invent
    spending amounts, income, ages, or skip a question on the customer's behalf.
    """
    text=" ".join(text.strip().split())
    t=text.casefold().replace("’","'").replace("–","-")
    if not field or not t or ("?" in text and field!="travel_focus"): return {}
    if re.search(r"\b(?:rather not|prefer not|don't want to (?:share|say|tell)|do not want to (?:share|say|tell)|skip (?:it|this|that)|not comfortable sharing)\b",t) or t.strip(".!")=="skip":
        return {"travel_focus":"general"} if field=="travel_focus" else {"declined_fields":[field]} if field in ("name","need","employment","income","age") else {}
    if re.search(r"\b(?:what|which|why|how|can you|could you|do you|are you)\b",t) and field not in ("need","travel_focus"):return {}
    if field=="employment":
        # "I'm salaried", "I mentioned earlier, I'm a salaried person",
        # and the bare category must all advance discovery.
        options=[
            ("self_employed",r"\b(?:self[ -]?employed|own (?:a |my )?business|business owner|freelancer|freelancing)\b|स्वरोजगार|अपना (?:व्यवसाय|बिजनेस)"),
            ("salaried",r"\b(?:salaried|salary employee|employed full[ -]?time|full[ -]?time employee|i (?:have|do) a job|i work (?:for|at) |i am employed)\b|नौकरी|नोकरी"),
            ("student",r"\bstudent\b|विद्यार्थी|छात्र"),
            ("retired",r"\bretired\b|सेवानिवृत्त|रिटायर्ड"),
            ("other",r"\b(?:unemployed|homemaker|housewife|between jobs)\b"),
        ]
        hits=[]
        for category,pattern in options:
            if re.search(pattern,t) and not re.search(r"\b(?:not|never) (?:a |an )?(?:salaried|self[ -]?employed|student|retired)\b",t): hits.append(category)
        return {"employment":hits[0]} if len(hits)==1 else {}
    if field=="name":
        # A first name is only inferred from a brief direct self-introduction.
        match=re.fullmatch(r"(?:my name is |i am |i'm |it's |it is |this is |call me )?([\wÀ-ž'-]+)[.! ]*",text,flags=re.I)
        if match:
            name=match.group(1)
            if name.casefold() not in {"hello","hi","hey","yes","no","okay","ok","skip","thanks","sorry","cashback","salaried","sure","test"} and name.isalpha():
                return {"name":name[:1].upper()+name[1:]}
        return {}
    if field=="need":
        if re.match(r"^(?:what (?:is|are|does|do)|how (?:does|do|much)|can you explain)",t):return {}
        categories=[]
        for cat,pat in (("groceries",r"\bgrocer(?:y|ies)\b|supermarket"),("dining",r"\b(?:food|dining|restaurants?|eating out|food delivery|swiggy|zomato)\b"),("travel",r"\b(?:travel|flights?|hotels?|lounge)\b"),("online",r"\b(?:online shopping|ecommerce|e-commerce)\b"),("utility",r"\b(?:utilities|utility|electricity)\b")):
            if re.search(pat,t):categories.append(cat)
        preference=None
        for key,pat in (("cashback",r"cash[ -]?back|कैशबैक"),("no_fee",r"lifetime[ -]?free|no annual fee|zero annual fee|no fees|low fees"),("travel",r"\b(?:travel|flight|lounge|miles)\b"),("upi",r"\bupi\b"),("fuel",r"\bfuel\b|petrol"),("amazon",r"\bamazon\b"),("utility",r"\butilit(?:y|ies)\b"),("balanced",r"\b(?:rewards|points|everyday|general spending)\b")):
            if re.search(pat,t):preference=key;break
        if not preference and categories:preference="cashback" if any(c in categories for c in ("groceries","dining","online")) else "balanced"
        return {**({"preference":preference} if preference else {}),**({"focus":categories} if categories else {})}
    if field=="travel_focus":
        for key,pattern in (("miles",r"\b(?:airline miles|air miles|flight miles|miles|points)\b"),("lounges",r"\blounge(?:s| access)?\b"),("hotel",r"\bhotel"),("forex",r"\b(?:forex|currency|overseas spending|foreign spending)\b"),("international",r"\b(?:international(?:ly)?|abroad|overseas)\b"),("domestic",r"\b(?:domestic|within india)\b"),("general",r"\b(?:both|all|anything|skip|recommend|suggest|no preference)\b")):
            if re.search(pattern,t):return {"travel_focus":key}
        return {}
    if field=="age":
        band=re.search(r"\b(early|mid|late)[ -]?(\d)0s\b",t)
        if band:
            base=int(band.group(2))*10
            offset={"early":(0,3),"mid":(4,6),"late":(7,9)}[band.group(1)]
            return {"age_range":[base+offset[0],base+offset[1]]}
        decade=re.search(r"\b(?:in my |in the )?(\d)0s\b",t)
        if decade:
            base=int(decade.group(1))*10
            return {"age_range":[base,base+9]}
    if field in ("income","age"):
        # Limit number recovery to explicit numeric values (Gemini extracts
        # written-out numbers normally). Indian digit separators are supported.
        if re.search(r"\b(?:annual|yearly|per year|gross|before tax|ctc|a year)\b",t) and field=="income":return {}
        if re.search(r"\b(?:not|maybe|guess)\b",t):return {}
        digits=re.findall(r"(?<!\w)\d[\d,]*(?:\.\d+)?",t)
        if not digits:return {}
        vals=[float(v.replace(",","")) for v in digits]
        if len(vals)>2:return {}
        if len(vals)==2 and not re.search(r"\b(?:to|between|and)\b|\d\s*-\s*\d",t):return {}
        n=min(vals)
        if field=="age":
            if len(vals)==1 and 18<=n<=120 and n.is_integer():return {"age":int(n)}
            if len(vals)==1 and 1<=n<18 and n.is_integer():return {"age":int(n)}
            return {}
        multiplier=100000 if re.search(r"\b(?:lakh|lac|lakhs|lacs)\b|लाख",t) else 1000 if re.search(r"\b(?:thousand|k)\b|हजार|हज़ार",t) or re.search(r"\dk\b",t) else 1
        if multiplier==1 and n<1000:return {} # ambiguous monthly units
        n*=multiplier
        return {"income":n} if 0<=n<=10_000_000 else {}
    return {}

def discovery_prompt(field,profile):
    if field=="need" and profile.get("name"):
        return "Lovely to meet you, "+profile["name"]+"! What matters most to you — cashback, travel rewards, low fees, or something else?"
    if field=="employment" and profile.get("focus"):
        labels={"groceries":"groceries","dining":"food and dining","online":"online shopping","travel":"travel","utility":"utilities"}
        focus=[labels.get(k,k) for k in profile["focus"]]
        if focus:return "Got it, "+ (profile.get("name") or "thank you") +". I'll focus on "+" and ".join(focus)+". Are you salaried, self-employed, a student, or retired?"
    return QUESTIONS.get(field)

def clean_spoken(text):
    text=text.replace("₹"," rupees ").replace("+ applicable taxes"," plus applicable taxes").replace("+ taxes"," plus taxes").replace(" + GST"," plus GST")
    return " ".join(text.split()).strip()

def pitch(rec):
    card=CARDS[rec["best_id"]]
    lead=card["name"]
    if lead.lower().find(card["bank"].lower())<0 and "SBI Card" not in lead and "ICICI" not in lead and "Axis Bank" not in lead:
        lead=card["bank"]+" "+lead
    # The pitch is assembled only from the exact current catalogue record,
    # including the condition associated with verified must-have benefits.
    row=next(r for r in rec["cards"] if r["card"]["id"]==card["id"])
    capability=next((x["evidence"] for x in row["requirement_checks"] if x["status"]=="matched" and not x["requirement"].startswith(("Maximum","Only","No joining"))),None)
    travel_focus=rec.get("travel_focus")
    if not capability and travel_focus in ("lounges","forex","hotel","miles"):
        options={"lounges":("unlimited_global_lounge","international_lounge","domestic_lounge","airport_lounge"),"forex":("zero_forex",),"hotel":("hotel_loyalty",),"miles":("airline_miles",)}
        if travel_focus=="miles" and "miles" in card["reward_summary"].lower():pass
        else:capability=next((card["verified_capabilities"][key] for key in options[travel_focus] if key in card["verified_capabilities"]),None)
    body=(capability or card["reward_summary"])+" "+card["fee_note"]
    if card["id"]=="hsbc_liveplus":
        body=card["reward_summary"].replace("qualifying accelerated-category spend","qualifying dining, food delivery and grocery spend")+" "+card["fee_note"]
    if card["id"]=="icici_amazon":
        # This benefit description is critical to distinguishing a wallet
        # balance from cash; read it from the canonical record.
        redemption=next((x for x in card["features"] if "Amazon Pay balance" in x),None)
        if redemption: body+=" "+redemption
    if card["availability"]=="invitation_only" and "invitation" not in body.lower():
        body+=" It's invitation-only."
    question="Would you like me to prepare the application details?" if card["availability"]=="standard" else CALLBACK
    return clean_spoken(f"I think {lead} is a good fit for you. {body} {question}")

def product_reply(result):
    status=result.get("status")
    if status=="clarify": return "Which exact card variant do you mean?"
    if result.get("issuer_notice"): return clean_spoken(result["issuer_notice"])
    f=result.get("facts")
    if not f: return "I can't verify that specific card or detail. "+CALLBACK
    topic=f["topic"]
    def related(keys):
        return " ".join(t for t in f["features"]+f["caveats"] if any(k in t.lower() for k in keys))
    sections={
        "fees":f["fee_note"],"rewards":f["reward_summary"],"benefits":f["reward_summary"]+" "+" ".join(f["features"][:2]),
        "eligibility":" ".join(f["eligibility"]["reasons"][:1]),
        "lounge":related(("lounge","priority pass","dreamfolks")),
        "forex":related(("forex","foreign currency","foreign-currency")),
        "exceptions":" ".join(f["caveats"][:2]),"availability":f["availability_note"],"application":f["availability_note"],
    }
    answer=sections.get(topic) or ""
    if status=="partial":
        return clean_spoken((answer+" " if answer else "")+"I can't confirm the exact detail. "+CALLBACK)
    if status=="answered" and answer:
        return clean_spoken(answer)
    return "I can't verify the exact detail. "+CALLBACK

def followup_reply(pending):
    if pending["kind"]=="application":
        return "I've prepared your application details. Please verify them on screen. Nothing will be sent to a bank."
    return "I've prepared the callback details. Please review them on screen. No executive will actually be contacted."

def safe_discovery_variant(field,observed):
    if field not in ("name","need","employment","income","age","travel_focus","lounge_scope") or not observed.strip():return False
    t=observed.casefold()
    if len(t.split())>55 or t.count("?")>1:return False
    if re.search(r"(?i)\b(?:HDFC|ICICI|SBI|Axis|IDFC|Citi|Amex|Niyo|RBL|HSBC|Kotak|IndusInd|ixigo|AU bank|I recommend|I'd suggest|guaranteed|approved|apply|application|free card|lif(e|e-)?time free)\b|[%₹]|\d",t):return False
    if re.search(r"\b(?:sorry|repeat|didn't catch|say that again)\b",t):return False
    patterns={
        "name":r"\b(?:your (?:first )?name|call you)\b",
        "need":r"\b(?:what (?:matters|are you looking for|benefits|would you like)|what (?:kind|type) of card|what.*looking for|which benefits)\b",
        "employment":r"\b(?:are you salaried|self[ -]?employed|occupation|what do you do|employment status)\b",
        "income":r"\b(?:monthly (?:income|salary|earnings)|earn per month|take.home|earn each month|income per month)\b",
        "age":r"\b(?:how old are you|your age|age range|how old)\b",
        "travel_focus":r"\b(?:what matters most|which.*(?:benefit|priority)|what.*(?:prioriti[sz]e|prefer|travel)|travel.*(?:mostly|prefer))\b",
        "lounge_scope":r"\b(?:domestic|india)\b.*\b(?:international|abroad|both)\b"}
    return bool(re.search(patterns[field],t) and "?" in observed)

def normalized(text):
    # Exact match after harmless punctuation/formatting differences only.
    text=unicodedata.normalize("NFKC",text).casefold().replace("₹"," rupees ").replace("%"," percent ").replace("&"," and ")
    text=re.sub(r"(?<=\d),(?=\d)","",text)
    return " ".join(re.findall(r"[^\W_]+",text,flags=re.UNICODE))

def native_matches(expected, observed):
    return bool(expected and observed and normalized(expected)==normalized(observed))

def explicit_fee_constraint(text):
    # Only unambiguous English exclusions, not questions about fees.
    t=text.casefold().replace("’","'")
    if re.search(r"\b(?:lifetime[ -]?free|zero joining and annual fee|no joining or annual fee)\b",t):
        return "lifetime_free"
    if re.search(r"\b(?:no|zero)\s+(?:annual|yearly|renewal)\s+fee",t) or re.search(r"(?:don't|do not|won't|will not)\s+(?:want to\s+)?pay.{0,70}(?:every year|annual|yearly|renewal|fee)",t) or re.search(r"(?:don't|do not)\s+want.{0,50}(?:annual|yearly|renewal)\s+fee",t):
        return "annual_free"
    return None

def enforce_fee(profile, text):
    found=explicit_fee_constraint(text)
    if not found: return profile,False
    req=dict(profile.get("requirements",{}))
    before=dict(req)
    if found=="lifetime_free":
        req["must_have"]=list(dict.fromkeys([*req.get("must_have",[]),"lifetime_free"]))
    else: req["max_annual_fee"]=0
    return {**profile,"requirements":req},req!=before

def enforce_lounge_scope(profile,text):
    """Do not silently interpret unspecified unlimited lounge access as
    limited access, or guess whether domestic/international are must-haves."""
    t=text.casefold()
    unlimited=bool(re.search(r"\bunlimited\b.{0,35}\blounges?\b|\blounges?\b.{0,35}\bunlimited\b",t))
    if not unlimited and not profile.get("lounge_scope_pending"): return profile,False
    global_=bool(re.search(r"\b(?:both|worldwide|global)\b",t))
    domestic=bool(re.search(r"\b(?:domestic|india|local)\b",t))
    international=bool(re.search(r"\b(?:international(?:ly)?|overseas|abroad)\b",t))
    scopes={"unlimited_global_lounge","unlimited_domestic_lounge","unlimited_international_lounge"}
    req=dict(profile.get("requirements",{}))
    prior=list(req.get("must_have",[]))
    if not (unlimited or global_ or domestic or international):return profile,False
    kept=[x for x in prior if x not in scopes]
    if global_ or domestic and international: kept.append("unlimited_global_lounge")
    elif domestic: kept.append("unlimited_domestic_lounge")
    elif international: kept.append("unlimited_international_lounge")
    req["must_have"]=kept
    new={**profile,"requirements":req}
    new.setdefault("preference","travel")
    if global_ or domestic or international:new.pop("lounge_scope_pending",None)
    else:new["lounge_scope_pending"]=True
    return new,new!=profile

# Deterministic local-language introductions and discovery only. Exact sourced
# product figures stay in their canonical English wording if native translation
# would evade the exact-output check.
LOCAL_DISCOVERY={
 "Hindi":("hi-IN",["नमस्ते, मैं मीरा हूँ। आपके लिए सही क्रेडिट कार्ड ढूँढने में मदद करूँगी। आपका नाम क्या है?","आपका नाम क्या है?","आपके लिए क्या ज़रूरी है — कैशबैक, यात्रा के फायदे या कम फीस?","आप नौकरी करते हैं, अपना व्यवसाय करते हैं, छात्र हैं या सेवानिवृत्त हैं?","टैक्स के बाद आपकी लगभग मासिक आय कितनी है?","आपकी उम्र कितनी है?"]),
 "Hinglish":("en-IN",["Hi, main Mira hoon. Aapke liye sahi credit card dhoondhne mein madad karungi. Aapka first name kya hai?","Aapka first name kya hai?","Aapko cashback, travel rewards, low fees ya kuch aur chahiye?","Aap salaried hain, self-employed, student ya retired?","Tax ke baad aapki approximate monthly income kitni hai?","Aapki age kitni hai?"]),
 "Marathi":("mr-IN",["नमस्कार, मी मीरा. तुमच्यासाठी योग्य क्रेडिट कार्ड शोधण्यात मी मदत करेन. तुमचं नाव काय आहे?","तुमचं नाव काय आहे?","तुम्हाला कॅशबॅक, प्रवासाचे फायदे की कमी शुल्क हवं आहे?","तुम्ही नोकरी करता, व्यवसाय करता, विद्यार्थी आहात की निवृत्त आहात?","कर वजा केल्यानंतर तुमचं अंदाजे मासिक उत्पन्न किती आहे?","तुमचं वय किती आहे?"]),
 "Tamil":("ta-IN",["வணக்கம், நான் மீரா. உங்களுக்கு ஏற்ற கிரெடிட் கார்டைக் கண்டறிய உதவுகிறேன். உங்கள் பெயர் என்ன?","உங்கள் பெயர் என்ன?","கேஷ்பேக், பயண வெகுமதிகள் அல்லது குறைந்த கட்டணம் எது முக்கியம்?","நீங்கள் சம்பள ஊழியரா, சுயதொழில் செய்பவரா, மாணவரா அல்லது ஓய்வுபெற்றவரா?","வரிக்குப் பிறகு உங்கள் தோராயமான மாத வருமானம் என்ன?","உங்கள் வயது என்ன?"]),
 "Telugu":("te-IN",["నమస్కారం, నేను మీరా. మీకు సరైన క్రెడిట్ కార్డ్ ఎంచుకోవడంలో సహాయం చేస్తాను. మీ పేరు ఏమిటి?","మీ పేరు ఏమిటి?","క్యాష్‌బ్యాక్, ప్రయాణ రివార్డులు లేదా తక్కువ ఫీజులు — మీకు ఏది ముఖ్యం?","మీరు ఉద్యోగం చేస్తున్నారా, స్వయం ఉపాధిలో ఉన్నారా, విద్యార్థా లేదా పదవీ విరమణ చేశారా?","పన్ను తర్వాత మీ నెలవారీ ఆదాయం సుమారుగా ఎంత?","మీ వయసు ఎంత?"]),
 "Bengali":("bn-IN",["নমস্কার, আমি মীরা। আপনার উপযুক্ত ক্রেডিট কার্ড খুঁজতে সাহায্য করব। আপনার নাম কী?","আপনার নাম কী?","ক্যাশব্যাক, ভ্রমণ রিওয়ার্ড না কম ফি — আপনার কাছে কোনটি গুরুত্বপূর্ণ?","আপনি চাকরি করেন, স্বনিযুক্ত, শিক্ষার্থী নাকি অবসরপ্রাপ্ত?","কর বাদ দিয়ে আপনার আনুমানিক মাসিক আয় কত?","আপনার বয়স কত?"]),
 "Gujarati":("gu-IN",["નમસ્તે, હું મીરા છું. તમને યોગ્ય ક્રેડિટ કાર્ડ શોધવામાં મદદ કરીશ. તમારું નામ શું છે?","તમારું નામ શું છે?","તમારે કેશબેક, મુસાફરીના લાભ કે ઓછી ફી જોઈએ છે?","તમે નોકરી કરો છો, સ્વરોજગારી કરો છો, વિદ્યાર્થી છો કે નિવૃત્ત છો?","કર બાદ તમારી અંદાજિત માસિક આવક કેટલી છે?","તમારી ઉંમર કેટલી છે?"]),
 "Kannada":("kn-IN",["ನಮಸ್ಕಾರ, ನಾನು ಮೀರಾ. ನಿಮಗೆ ಸೂಕ್ತವಾದ ಕ್ರೆಡಿಟ್ ಕಾರ್ಡ್ ಹುಡುಕಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ. ನಿಮ್ಮ ಹೆಸರು ಏನು?","ನಿಮ್ಮ ಹೆಸರು ಏನು?","ನಿಮಗೆ ಕ್ಯಾಶ್‌ಬ್ಯಾಕ್, ಪ್ರಯಾಣದ ಬಹುಮಾನಗಳು ಅಥವಾ ಕಡಿಮೆ ಶುಲ್ಕ ಮುಖ್ಯವೇ?","ನೀವು ಉದ್ಯೋಗಿಯೇ, ಸ್ವಯಂ ಉದ್ಯೋಗಿಯೇ, ವಿದ್ಯಾರ್ಥಿಯೇ ಅಥವಾ ನಿವೃತ್ತರೇ?","ತೆರಿಗೆಯ ನಂತರ ನಿಮ್ಮ ಅಂದಾಜು ಮಾಸಿಕ ಆದಾಯ ಎಷ್ಟು?","ನಿಮ್ಮ ವಯಸ್ಸು ಎಷ್ಟು?"]),
 "Malayalam":("ml-IN",["നമസ്കാരം, ഞാൻ മീര. നിങ്ങൾക്ക് അനുയോജ്യമായ ക്രെഡിറ്റ് കാർഡ് കണ്ടെത്താൻ സഹായിക്കാം. നിങ്ങളുടെ പേര് എന്താണ്?","നിങ്ങളുടെ പേര് എന്താണ്?","ക്യാഷ്ബാക്ക്, യാത്രാ റിവാർഡുകൾ, കുറഞ്ഞ ഫീസ് എന്നിവയിൽ ഏതാണ് പ്രധാനം?","നിങ്ങൾ ജോലിക്കാരനാണോ, സ്വയം തൊഴിൽ ചെയ്യുന്നയാളാണോ, വിദ്യാർത്ഥിയാണോ, വിരമിച്ചയാളാണോ?","നികുതിക്ക് ശേഷമുള്ള നിങ്ങളുടെ ഏകദേശ മാസവരുമാനം എത്രയാണ്?","നിങ്ങളുടെ പ്രായം എത്രയാണ്?"]),
 "Punjabi":("pa-IN",["ਸਤ ਸ੍ਰੀ ਅਕਾਲ, ਮੈਂ ਮੀਰਾ ਹਾਂ। ਮੈਂ ਤੁਹਾਨੂੰ ਢੁਕਵਾਂ ਕ੍ਰੈਡਿਟ ਕਾਰਡ ਲੱਭਣ ਵਿੱਚ ਮਦਦ ਕਰਾਂਗੀ। ਤੁਹਾਡਾ ਨਾਮ ਕੀ ਹੈ?","ਤੁਹਾਡਾ ਨਾਮ ਕੀ ਹੈ?","ਕੈਸ਼ਬੈਕ, ਯਾਤਰਾ ਦੇ ਲਾਭ ਜਾਂ ਘੱਟ ਫੀਸ — ਤੁਹਾਡੇ ਲਈ ਕੀ ਜ਼ਰੂਰੀ ਹੈ?","ਤੁਸੀਂ ਨੌਕਰੀ ਕਰਦੇ ਹੋ, ਆਪਣਾ ਕੰਮ ਕਰਦੇ ਹੋ, ਵਿਦਿਆਰਥੀ ਹੋ ਜਾਂ ਸੇਵਾਮੁਕਤ ਹੋ?","ਟੈਕਸ ਤੋਂ ਬਾਅਦ ਤੁਹਾਡੀ ਲਗਭਗ ਮਹੀਨਾਵਾਰ ਆਮਦਨ ਕਿੰਨੀ ਹੈ?","ਤੁਹਾਡੀ ਉਮਰ ਕਿੰਨੀ ਹੈ?"]),
 "Urdu":("ur-IN",["السلام علیکم، میں میرا ہوں۔ آپ کے لیے مناسب کریڈٹ کارڈ تلاش کرنے میں مدد کروں گی۔ آپ کا نام کیا ہے؟","آپ کا نام کیا ہے؟","کیش بیک، سفری انعامات یا کم فیس — آپ کے لیے کیا اہم ہے؟","آپ ملازمت کرتے ہیں، اپنا کاروبار کرتے ہیں، طالب علم ہیں یا ریٹائرڈ ہیں؟","ٹیکس کے بعد آپ کی تقریباً ماہانہ آمدنی کتنی ہے؟","آپ کی عمر کتنی ہے؟"]),
}
def localized_discovery(text,language):
    phrases=[OPENING,*QUESTIONS.values()]
    if language in LOCAL_DISCOVERY and text in phrases:
        lang, translations=LOCAL_DISCOVERY[language]
        index=phrases.index(text)
        if index<len(translations):return translations[index],lang
    return text,"en-IN"
