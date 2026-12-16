import recovery
"""Deterministic business replies and profile progression for the voice relay.

Gemini interprets conversation and calls tools. Business speech is accepted only
when it matches the authoritative reply. The browser can voice a verified script
if the native audio transcript does not match. Never play an ungrounded pitch.
"""
import re
import unicodedata
from engine import CARDS, recommend, merge_profile, clean_name
from languages import LOCALES, local_discovery_safe, role_reply, normalize_digits, translation_safe

OPENING = "Hi, I'm Mira from Aster Card Advisor. I'm here to help you find a credit card that suits your needs. May I know your first name?"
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
        if field=="income" and profile.get("employment")=="student":
            if profile.get("stipend") in ("no","declined") or profile.get("stipend_amount") is not None:continue
            return "income",discovery_prompt("income",profile)
        if field in declined or (field=="income" and profile.get("income_declined")): continue
        if field=="need":
            req=profile.get("requirements",{})
            if profile.get("preference") or profile.get("spend") or req.get("must_have") or req.get("product_id") or req.get("issuer") or "max_annual_fee" in req: continue
        elif field=="age" and profile.get("age_range"): continue
        elif profile.get(field) is not None: continue
        return field, discovery_prompt(field,profile) if field=="employment" else QUESTIONS[field]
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
    t=normalize_digits(text).replace("’","'").replace("–","-")
    if not field or not t or ("?" in text and field!="travel_focus"): return {}
    if re.search(r"\b(?:rather not|prefer not|don't want to (?:share|say|tell)|do not want to (?:share|say|tell)|skip (?:it|this|that)|not comfortable sharing)\b",t) or t.strip(".!।") in ("skip","छोड़ो","छोड़ दीजिए","रहने दो","सोडा","नको सांगायला"):
        return {"travel_focus":"general"} if field=="travel_focus" else {"declined_fields":[field]} if field in ("name","need","employment","income","age") else {}
    if re.search(r"\b(?:what|which|why|how|can you|could you|do you|are you)\b",t) and field not in ("need","travel_focus"):return {}
    if field=="employment":
        # "I'm salaried", "I mentioned earlier, I'm a salaried person",
        # and the bare category must all advance discovery.
        options=[
            ("self_employed",r"\b(?:self[ -]?employed|own (?:a |my )?business|business owner|freelancer|freelancing)\b|स्वरोजगार|अपना (?:व्यवसाय|बिजनेस|बिज़नेस|काम)|खुद का (?:काम|बिजनेस|बिज़नेस)|स्वतःचा व्यवसाय|स्वयंरोजगार|apna (?:business|kaam)|self employed"),
            ("salaried",r"\b(?:salaried|salary employee|employed full[ -]?time|full[ -]?time employee|i (?:have|do) a job|i work (?:for|at) |i am employed)\b|नौकरी|नोकरी|सैलरीड|वेतनभोगी|naukri|job karta|job karti"),
            ("student",r"\bstudent\b|विद्यार्थी|छात्र|स्टूडेंट|स्टुडंट|स्टूडेन्ट|विद्यार्थिनी"),
            ("retired",r"\bretired\b|सेवानिवृत्त|रिटायर्ड"),
            ("other",r"\b(?:unemployed|homemaker|housewife|between jobs)\b"),
        ]
        hits=[]
        for category,pattern in options:
            if re.search(pattern,t) and not re.search(r"\b(?:not|never) (?:a |an )?(?:salaried|self[ -]?employed|student|retired)\b",t): hits.append(category)
        result={"employment":hits[0]} if len(hits)==1 else {}
        if not re.search(r"lakh|salary of|earning|experience|हजार|लाख|अनुभव|thousand|years of|years in|years as|for \d|\d+k\b",t):
            age=recover_profile("age",text)
            if age.get("age",18)>=18 and (result or re.search(r"age|years old|उम्र|वय|^\d{2}$",t)):result.update(age)
        return result
    if field=="name":
        # Preserve Indian script names, including combining marks.
        local=re.fullmatch(r"(?:मेरा नाम|माझं नाव|माझे नाव|माझं नांव|माझे नांव|mera naam|majha naav|என் பெயர்|నా పేరు|আমার নাম|મારું નામ|ನನ್ನ ಹೆಸರು|എന്റെ പേര്|ਮੇਰਾ ਨਾਮ|میرا نام)\s+(.{1,40}?)(?:\s+(?:है|आहे|hai|ahe|aahe))?[.!। ]*",text,re.I)
        if local:
            name=re.sub(r"\s+(?:है|आहे|hai|ahe|aahe)$","",local.group(1).strip(),flags=re.I)
            try:return {"name":clean_name(name)}
            except ValueError:return {}
        if re.fullmatch(r"[अ-ह][ऀ-ॿ]{1,25}[।.!]?",text) and text.strip("।.!") not in ("हाँ","नहीं","नमस्ते","हैलो","हिंदी","मराठी","हो","नाही"):
            try:return {"name":clean_name(text.strip("।.!"))}
            except ValueError:return {}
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
        for cat,pat in (("groceries",r"\bgrocer(?:y|ies)\b|supermarket|किराना|किराने|ग्रॉसरी|किराणा|grocery|kirana"),("dining",r"\b(?:food|dining|restaurants?|eating out|food delivery|swiggy|zomato)\b|खाना|खाने|भोजन|रेस्टोरेंट|रेस्तरां|जेवण|खाद्य|food|khana"),("travel",r"\b(?:travel|flights?|hotels?|lounge)\b|यात्रा|ट्रैवल|ट्रॅव्हल|प्रवास|लाउंज|लाऊंज|होटल|हॉटेल"),("online",r"\b(?:online shopping|ecommerce|e-commerce)\b|ऑनलाइन खरीदारी|ऑनलाइन शॉपिंग"),("utility",r"\b(?:utilities|utility|electricity)\b")):
            if re.search(pat,t):categories.append(cat)
        preference=None
        for key,pat in (("cashback",r"cash[ -]?back|कैश ?बैक|कॅशबॅक|कैशबेक|ক্যাশব্যাক|கேஷ்பேக்|క్యాష్‌బ్యాక్|કેશબેક|ಕ್ಯಾಶ್‌ಬ್ಯಾಕ್|ക്യാഷ്ബാക്ക്"),("no_fee",r"lifetime[ -]?free|no annual fee|zero annual fee|no fees|low fees|बिना फीस|कोई फीस नहीं|मोफत|कमी शुल्क"),("travel",r"\b(?:travel|flight|lounge|miles)\b|यात्रा|ट्रैवल|प्रवास|लाउंज|लाऊंज|माइल्स|माईल्स"),("upi",r"\bupi\b"),("fuel",r"\bfuel\b|petrol"),("amazon",r"\bamazon\b"),("utility",r"\butilit(?:y|ies)\b"),("balanced",r"\b(?:rewards|points|everyday|general spending)\b")):
            if re.search(pat,t):preference=key;break
        if not preference and categories:preference="cashback" if any(c in categories for c in ("groceries","dining","online")) else "balanced"
        return {**({"preference":preference} if preference else {}),**({"focus":categories} if categories else {})}
    if field=="travel_focus":
        for key,pattern in (("miles",r"\b(?:airline miles|air miles|flight miles|miles|points)\b|माइल्स|माईल्स|पॉइंट्स"),("lounges",r"\blounge(?:s| access)?\b|लाउंज|लाऊंज"),("hotel",r"\bhotel|होटल|हॉटेल"),("forex",r"\b(?:forex|currency|overseas spending|foreign spending)\b|विदेशी मुद्रा|फॉरेक्स|परदेशी खर्च"),("international",r"\b(?:international(?:ly)?|abroad|overseas)\b|विदेश|इंटरनेशनल|आंतरराष्ट्रीय"),("domestic",r"\b(?:domestic|within india)\b|घरेलू|भारत में|भारतात|देशांतर्गत"),("general",r"\b(?:both|all|anything|skip|recommend|suggest|no preference)\b")):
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
        if re.search(r"\b(?:annual|yearly|per year|gross|before tax|ctc|a year)\b|सालाना|वार्षिक|वर्षाला",t) and field=="income":return {}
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
        multiplier=100000 if re.search(r"\b(?:lakh|lac|lakhs|lacs)\b|लाख|लक्ष",t) else 1000 if re.search(r"\b(?:thousand|k)\b|हजार|हज़ार",t) or re.search(r"\dk\b",t) else 1
        if multiplier==1 and n<1000:return {} # ambiguous monthly units
        n*=multiplier
        return {"income":n} if 0<=n<=10_000_000 else {}
    return {}

def discovery_prompt(field,profile):
    if field=="income" and profile.get("employment")=="student":return AMOUNT if profile.get("stipend")=="yes" else STIPEND
    if field=="need" and profile.get("name"):
        return "Lovely to meet you, "+profile["name"]+"! What matters most to you — cashback, travel rewards, low fees, or something else?"
    if field=="employment" and not (profile.get("age") or profile.get("age_range") or "age" in profile.get("declined_fields",[])):
        return ("I’ll focus on groceries. " if "groceries" in profile.get("focus",[]) else "")+recovery.PAIR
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
    if card["id"]=="sbi_cashback" and not capability:
        body="5% cashback on eligible online spending, capped at ₹2,000 per statement cycle. ₹999 joining/renewal plus applicable taxes; renewal waiver at ₹2 lakh eligible annual spend."
    if card["id"]=="hsbc_liveplus":
        body="10% on qualifying dining, food delivery and grocery spend, capped at ₹1,200 a month combined. ₹999 joining/annual plus applicable taxes; renewal waiver on qualifying annual spend above ₹2 lakh."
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
    return recovery.REVIEW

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
    text=normalize_digits(text).replace("₹"," rupees ").replace("%"," percent ").replace("&"," and ")
    text=re.sub(r"(?<=\d),(?=\d)","",text)
    text=re.sub(r"\b(?:rs\.?|inr|rupee)\b","rupees",text)
    text=re.sub(r"\b(\d+(?:\.\d+)?(?:\s+(?:lakh|lakhs|thousand|crore))?)\s+rupees\b",r"rupees \1",text)
    text=re.sub(r"plus (?:applicable )?tax(?:es)?\b","plus taxes",text)
    return " ".join(re.findall(r"[^\W_]+",text,flags=re.UNICODE))

def native_matches(expected, observed):
    return bool(expected and observed and normalized(expected)==normalized(observed))

def explicit_fee_constraint(text):
    # Only unambiguous English exclusions, not questions about fees.
    t=text.casefold().replace("’","'")
    if re.search(r"\b(?:lifetime[ -]?free|zero joining and annual fee|no joining or annual fee)\b|लाइफटाइम फ्री|आजीवन मुफ्त|आजीवन मोफत|बिना जॉइनिंग और सालाना फीस",t):
        return "lifetime_free"
    if re.search(r"\b(?:no|zero)\s+(?:annual|yearly|renewal)\s+fee",t) or re.search(r"(?:don't|do not|won't|will not)\s+(?:want to\s+)?pay.{0,70}(?:every year|annual|yearly|renewal|fee)",t) or re.search(r"(?:don't|do not)\s+want.{0,50}(?:annual|yearly|renewal)\s+fee",t):
        return "annual_free"
    if re.search(r"(?:फीस|शुल्क|fee).{0,30}(?:नहीं|नही|नको|nahi)|(?:नहीं|नही|नको|nahi).{0,25}(?:फीस|शुल्क|fee)|सालाना फीस नहीं|वार्षिक शुल्क नको",t) and "?" not in t:return "annual_free"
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
    unlimited=bool(re.search(r"\bunlimited\b.{0,35}\blounges?\b|\blounges?\b.{0,35}\bunlimited\b|(?:अनलिमिटेड|अमर्यादित|अमर्याद).{0,35}(?:लाउंज|लाऊंज|lounge)|(?:लाउंज|लाऊंज).{0,35}(?:अनलिमिटेड|अमर्यादित)",t))
    if not unlimited and not profile.get("lounge_scope_pending"): return profile,False
    global_=bool(re.search(r"\b(?:both|worldwide|global|dono)\b|दोनों|दोन्ही",t))
    domestic=bool(re.search(r"\b(?:domestic|india|local)\b|घरेलू|भारत में|भारतात|देशांतर्गत",t))
    international=bool(re.search(r"\b(?:international(?:ly)?|overseas|abroad)\b|विदेश|आंतरराष्ट्रीय|इंटरनेशनल",t))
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
 "Hindi":("hi-IN",["नमस्ते, मैं Aster Card Advisor से मीरा हूँ। आपके लिए सही क्रेडिट कार्ड ढूँढने में मदद करूँगी। आपका नाम क्या है?","आपका नाम क्या है?","आपके लिए क्या ज़रूरी है — कैशबैक, यात्रा के फायदे या कम फीस?","आप नौकरी करते हैं, अपना व्यवसाय करते हैं, छात्र हैं या सेवानिवृत्त हैं?","टैक्स के बाद आपकी लगभग मासिक आय कितनी है?","आपकी उम्र कितनी है?"]),
 "Hinglish":("en-IN",["Hi, main Aster Card Advisor se Mira hoon. Aapke liye sahi credit card dhoondhne mein madad karungi. Aapka first name kya hai?","Aapka first name kya hai?","Aapko cashback, travel rewards, low fees ya kuch aur chahiye?","Aap salaried hain, self-employed, student ya retired?","Tax ke baad aapki approximate monthly income kitni hai?","Aapki age kitni hai?"]),
 "Marathi":("mr-IN",["नमस्कार, मी Aster Card Advisor मधून मीरा बोलतेय. तुमच्यासाठी योग्य क्रेडिट कार्ड शोधण्यात मी मदत करेन. तुमचं नाव काय आहे?","तुमचं नाव काय आहे?","तुम्हाला कॅशबॅक, प्रवासाचे फायदे की कमी शुल्क हवं आहे?","तुम्ही नोकरी करता, व्यवसाय करता, विद्यार्थी आहात की निवृत्त आहात?","कर वजा केल्यानंतर तुमचं अंदाजे मासिक उत्पन्न किती आहे?","तुमचं वय किती आहे?"]),
 "Tamil":("ta-IN",["வணக்கம், நான் மீரா. உங்களுக்கு ஏற்ற கிரெடிட் கார்டைக் கண்டறிய உதவுகிறேன். உங்கள் பெயர் என்ன?","உங்கள் பெயர் என்ன?","கேஷ்பேக், பயண வெகுமதிகள் அல்லது குறைந்த கட்டணம் எது முக்கியம்?","நீங்கள் சம்பள ஊழியரா, சுயதொழில் செய்பவரா, மாணவரா அல்லது ஓய்வுபெற்றவரா?","வரிக்குப் பிறகு உங்கள் தோராயமான மாத வருமானம் என்ன?","உங்கள் வயது என்ன?"]),
 "Telugu":("te-IN",["నమస్కారం, నేను మీరా. మీకు సరైన క్రెడిట్ కార్డ్ ఎంచుకోవడంలో సహాయం చేస్తాను. మీ పేరు ఏమిటి?","మీ పేరు ఏమిటి?","క్యాష్‌బ్యాక్, ప్రయాణ రివార్డులు లేదా తక్కువ ఫీజులు — మీకు ఏది ముఖ్యం?","మీరు ఉద్యోగం చేస్తున్నారా, స్వయం ఉపాధిలో ఉన్నారా, విద్యార్థా లేదా పదవీ విరమణ చేశారా?","పన్ను తర్వాత మీ నెలవారీ ఆదాయం సుమారుగా ఎంత?","మీ వయసు ఎంత?"]),
 "Bengali":("bn-IN",["নমস্কার, আমি মীরা। আপনার উপযুক্ত ক্রেডিট কার্ড খুঁজতে সাহায্য করব। আপনার নাম কী?","আপনার নাম কী?","ক্যাশব্যাক, ভ্রমণ রিওয়ার্ড না কম ফি — আপনার কাছে কোনটি গুরুত্বপূর্ণ?","আপনি চাকরি করেন, স্বনিযুক্ত, শিক্ষার্থী নাকি অবসরপ্রাপ্ত?","কর বাদ দিয়ে আপনার আনুমানিক মাসিক আয় কত?","আপনার বয়স কত?"]),
 "Gujarati":("gu-IN",["નમસ્તે, હું મીરા છું. તમને યોગ્ય ક્રેડિટ કાર્ડ શોધવામાં મદદ કરીશ. તમારું નામ શું છે?","તમારું નામ શું છે?","તમારે કેશબેક, મુસાફરીના લાભ કે ઓછી ફી જોઈએ છે?","તમે નોકરી કરો છો, સ્વરોજગારી કરો છો, વિદ્યાર્થી છો કે નિવૃત્ત છો?","કર બાદ તમારી અંદાજિત માસિક આવક કેટલી છે?","તમારી ઉંમર કેટલી છે?"]),
 "Kannada":("kn-IN",["ನಮಸ್ಕಾರ, ನಾನು ಮೀರಾ. ನಿಮಗೆ ಸೂಕ್ತವಾದ ಕ್ರೆಡಿಟ್ ಕಾರ್ಡ್ ಹುಡುಕಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ. ನಿಮ್ಮ ಹೆಸರು ಏನು?","ನಿಮ್ಮ ಹೆಸರು ಏನು?","ನಿಮಗೆ ಕ್ಯಾಶ್‌ಬ್ಯಾಕ್, ಪ್ರಯಾಣದ ಬಹುಮಾನಗಳು ಅಥವಾ ಕಡಿಮೆ ಶುಲ್ಕ ಮುಖ್ಯವೇ?","ನೀವು ಉದ್ಯೋಗಿಯೇ, ಸ್ವಯಂ ಉದ್ಯೋಗಿಯೇ, ವಿದ್ಯಾರ್ಥಿಯೇ ಅಥವಾ ನಿವೃತ್ತರೇ?","ತೆರಿಗೆಯ ನಂತರ ನಿಮ್ಮ ಅಂದಾಜು ಮಾಸಿಕ ಆದಾಯ ಎಷ್ಟು?","ನಿಮ್ಮ ವಯಸ್ಸು ಎಷ್ಟು?"]),
 "Malayalam":("ml-IN",["നമസ്കാരം, ഞാൻ മീര. നിങ്ങൾക്ക് അനുയോജ്യമായ ക്രെഡിറ്റ് കാർഡ് കണ്ടെത്താൻ സഹായിക്കാം. നിങ്ങളുടെ പേര് എന്താണ്?","നിങ്ങളുടെ പേര് എന്താണ്?","ക്യാഷ്ബാക്ക്, യാത്രാ റിവാർഡുകൾ, കുറഞ്ഞ ഫീസ് എന്നിവയിൽ ഏതാണ് പ്രധാനം?","നിങ്ങൾ ജോലിക്കാരനാണോ, സ്വയം തൊഴിൽ ചെയ്യുന്നയാളാണോ, വിദ്യാർത്ഥിയാണോ, വിരമിച്ചയാളാണോ?","നികുതിക്ക് ശേഷമുള്ള നിങ്ങളുടെ ഏകദേശ മാസവരുമാനം എത്രയാണ്?","നിങ്ങളുടെ പ്രായം എത്രയാണ്?"]),
 "Punjabi":("pa-IN",["ਸਤ ਸ੍ਰੀ ਅਕਾਲ, ਮੈਂ ਮੀਰਾ ਹਾਂ। ਮੈਂ ਤੁਹਾਨੂੰ ਢੁਕਵਾਂ ਕ੍ਰੈਡਿਟ ਕਾਰਡ ਲੱਭਣ ਵਿੱਚ ਮਦਦ ਕਰਾਂਗੀ। ਤੁਹਾਡਾ ਨਾਮ ਕੀ ਹੈ?","ਤੁਹਾਡਾ ਨਾਮ ਕੀ ਹੈ?","ਕੈਸ਼ਬੈਕ, ਯਾਤਰਾ ਦੇ ਲਾਭ ਜਾਂ ਘੱਟ ਫੀਸ — ਤੁਹਾਡੇ ਲਈ ਕੀ ਜ਼ਰੂਰੀ ਹੈ?","ਤੁਸੀਂ ਨੌਕਰੀ ਕਰਦੇ ਹੋ, ਆਪਣਾ ਕੰਮ ਕਰਦੇ ਹੋ, ਵਿਦਿਆਰਥੀ ਹੋ ਜਾਂ ਸੇਵਾਮੁਕਤ ਹੋ?","ਟੈਕਸ ਤੋਂ ਬਾਅਦ ਤੁਹਾਡੀ ਲਗਭਗ ਮਹੀਨਾਵਾਰ ਆਮਦਨ ਕਿੰਨੀ ਹੈ?","ਤੁਹਾਡੀ ਉਮਰ ਕਿੰਨੀ ਹੈ?"]),
 "Urdu":("ur-IN",["السلام علیکم، میں میرا ہوں۔ آپ کے لیے مناسب کریڈٹ کارڈ تلاش کرنے میں مدد کروں گی۔ آپ کا نام کیا ہے؟","آپ کا نام کیا ہے؟","کیش بیک، سفری انعامات یا کم فیس — آپ کے لیے کیا اہم ہے؟","آپ ملازمت کرتے ہیں، اپنا کاروبار کرتے ہیں، طالب علم ہیں یا ریٹائرڈ ہیں؟","ٹیکس کے بعد آپ کی تقریباً ماہانہ آمدنی کتنی ہے؟","آپ کی عمر کتنی ہے؟"]),
}
LOCAL_EXTRA={
 "Hindi":{
    QUESTIONS["travel_focus"]:"यात्रा के लिए आपको क्या ज़्यादा चाहिए — एयरलाइन माइल्स, एयरपोर्ट लाउंज, होटल के फायदे या विदेश में खर्च पर बचत?",
    "Do you need unlimited lounge access in India, internationally, or both?":"आपको अनलिमिटेड लाउंज एक्सेस भारत में चाहिए, विदेश में या दोनों जगह?",
    CALLBACK:"क्या मैं किसी कार्ड विशेषज्ञ से आपके लिए कॉलबैक की व्यवस्था करूँ?",
    "I'm here. What would you like to know?":"मैं यहाँ हूँ। आप क्या जानना चाहेंगे?",
    "Understood. I'll stop here. Have a good day.":"ठीक है, मैं यहीं रुकती हूँ। आपका दिन अच्छा रहे।",
    "Language switched. We can continue in your preferred language.":"बिल्कुल, अब हम हिंदी में बात कर सकते हैं।",
 },
 "Marathi":{
    QUESTIONS["travel_focus"]:"प्रवासासाठी तुम्हाला काय जास्त महत्त्वाचे आहे — एअरलाइन माइल्स, विमानतळ लाऊंज, हॉटेलचे फायदे की परदेशातील खर्चावर बचत?",
    "Do you need unlimited lounge access in India, internationally, or both?":"तुम्हाला अमर्याद लाऊंज प्रवेश भारतात, परदेशात की दोन्हीकडे हवा आहे?",
    CALLBACK:"तुमच्यासाठी कार्ड तज्ज्ञांचा कॉलबॅक ठरवू का?",
    "I'm here. What would you like to know?":"मी इथे आहे. तुम्हाला काय जाणून घ्यायचं आहे?",
    "Understood. I'll stop here. Have a good day.":"ठीक आहे, मी इथेच थांबते. तुमचा दिवस छान जावो.",
    "Language switched. We can continue in your preferred language.":"नक्कीच, आता आपण मराठीत बोलू शकतो.",
 },
 "Hinglish":{
    QUESTIONS["travel_focus"]:"Travel ke liye aapko kya chahiye — airline miles, airport lounges, hotel benefits ya overseas spending par saving?",
    "Do you need unlimited lounge access in India, internationally, or both?":"Aapko unlimited lounge access India mein, abroad, ya dono jagah chahiye?",
    CALLBACK:"Kya main card specialist ka callback arrange kar doon?",
    "I'm here. What would you like to know?":"Main yahin hoon. Aap kya jaan na chahenge?",
    "Understood. I'll stop here. Have a good day.":"Theek hai, main yahin rukti hoon. Aapka din achha ho.",
    "Language switched. We can continue in your preferred language.":"Bilkul, ab hum Hinglish mein baat kar sakte hain.",
 }
}
def frequent_local_pitch(text,language):
    if language not in ("Hindi","Marathi","Hinglish"):return None
    templates={
      "sbi_cashback":{
        "Hindi":"CASHBACK SBI Card आपके लिए अच्छा है। पात्र ऑनलाइन खर्च पर 5% कैशबैक, हर स्टेटमेंट साइकल में अधिकतम 2,000 रुपये। जॉइनिंग और रिन्यूअल फीस 999 रुपये और टैक्स; 2 लाख रुपये के पात्र सालाना खर्च पर रिन्यूअल फीस माफ। क्या मैं आपके आवेदन की जानकारी तैयार करूँ?",
        "Marathi":"CASHBACK SBI Card तुमच्यासाठी योग्य आहे. पात्र ऑनलाइन खर्चावर 5% कॅशबॅक, प्रत्येक स्टेटमेंट सायकलला कमाल 2,000 रुपये. जॉइनिंग आणि रिन्यूअल शुल्क 999 रुपये आणि कर; 2 लाख रुपये पात्र वार्षिक खर्चावर रिन्यूअल शुल्क माफ. अर्जाची माहिती तयार करू का?",
        "Hinglish":"CASHBACK SBI Card aapke liye achha hai. Eligible online spend par 5% cashback, har statement cycle mein maximum 2,000 rupees. Joining aur renewal fee 999 rupees plus taxes; 2 lakh eligible annual spend par renewal fee waive. Kya main application details prepare karoon?"
      },
      "hsbc_liveplus":{
        "Hindi":"HSBC India Live+ Credit Card अच्छा विकल्प है। पात्र डाइनिंग, फूड डिलीवरी और किराने के खर्च पर 10% कैशबैक, हर महीने कुल अधिकतम 1,200 रुपये। जॉइनिंग और सालाना फीस 999 रुपये और टैक्स; 2 लाख रुपये से अधिक पात्र सालाना खर्च पर रिन्यूअल फीस माफ। क्या मैं आवेदन की जानकारी तैयार करूँ?",
        "Marathi":"HSBC India Live+ Credit Card चांगला पर्याय आहे. पात्र जेवण, फूड डिलिव्हरी आणि किराणा खर्चावर 10% कॅशबॅक, महिन्याला एकूण कमाल 1,200 रुपये. जॉइनिंग आणि वार्षिक शुल्क 999 रुपये आणि कर; 2 लाख रुपयांपेक्षा अधिक पात्र वार्षिक खर्चावर रिन्यूअल शुल्क माफ. अर्जाची माहिती तयार करू का?",
        "Hinglish":"HSBC India Live+ Credit Card achha option hai. Eligible dining, food delivery aur groceries par 10% cashback, mahine mein combined maximum 1,200 rupees. Joining aur annual fee 999 rupees plus taxes; 2 lakh se zyada eligible annual spend par renewal fee waive. Kya application details prepare karoon?"
      },
      "au_ixigo":{
        "Hindi":"AU Small Finance Bank ixigo AU Credit Card अच्छा विकल्प है। विदेशी खर्च पर जीरो फॉरेक्स मार्कअप और पात्र ixigo ट्रैवल बुकिंग पर 10% तक छूट। लाइफटाइम फ्री ऑफर सीमित अवधि का है; आपके ऑफर की फीस की पुष्टि ज़रूरी है। क्या मैं आवेदन की जानकारी तैयार करूँ?",
        "Marathi":"AU Small Finance Bank ixigo AU Credit Card चांगला पर्याय आहे. परदेशी खर्चावर झिरो फॉरेक्स मार्कअप आणि पात्र ixigo ट्रॅव्हल बुकिंगवर 10% पर्यंत सूट. लाइफटाइम फ्री ऑफर मर्यादित कालावधीची आहे; तुमच्या ऑफरचे शुल्क निश्चित करणे आवश्यक आहे. अर्जाची माहिती तयार करू का?",
        "Hinglish":"AU Small Finance Bank ixigo AU Credit Card achha option hai. Foreign spends par zero forex markup aur eligible ixigo travel bookings par 10% tak discount. Lifetime-free offer limited period ke liye hai; actual offer ki fee confirm karni hogi. Kya application details prepare karoon?"
      },
      "icici_amazon":{
        "Hindi":"Amazon Pay ICICI Bank Credit Card अच्छा विकल्प है। पात्र Amazon India खरीदारी पर Prime में 5%, non-Prime में 3%; पात्र Amazon Pay पार्टनर पर 2% और बाकी पात्र खर्च पर 1%। जॉइनिंग या सालाना फीस नहीं। रिवॉर्ड Amazon Pay balance में मिलते हैं, स्टेटमेंट कैशबैक नहीं। क्या मैं आवेदन की जानकारी तैयार करूँ?",
        "Marathi":"Amazon Pay ICICI Bank Credit Card चांगला पर्याय आहे. पात्र Amazon India खरेदीवर Prime साठी 5%, non-Prime साठी 3%; पात्र Amazon Pay पार्टनरवर 2% आणि इतर पात्र खर्चावर 1%. जॉइनिंग किंवा वार्षिक शुल्क नाही. रिवॉर्ड Amazon Pay balance मध्ये मिळतात, स्टेटमेंट कॅशबॅक नाही. अर्जाची माहिती तयार करू का?",
        "Hinglish":"Amazon Pay ICICI Bank Credit Card achha option hai. Eligible Amazon India purchases par Prime ko 5%, non-Prime ko 3%; eligible Amazon Pay partners par 2% aur baaki eligible spend par 1%. Joining ya annual fee nahi. Rewards Amazon Pay balance mein milte hain, statement cashback nahi. Kya application details prepare karoon?"
      },
    }
    for cid,translations in templates.items():
        card=CARDS.get(cid)
        if not card:continue
        canonical=pitch({"best_id":cid,"cards":[{"card":card,"requirement_checks":[]}]})
        if text==canonical:
            localized=translations[language]
            # Template is tied to exact current source figures; don't use it
            # after a catalogue fact changes unless revalidated.
            if translation_safe(canonical,localized,language):return localized
    return None

INTRO="Hi, I'm Mira from Aster Card Advisor. "
def localized_discovery(text,language):
    if text in STUDENT_TEXT and language in ("Hindi","Marathi","Hinglish"):
        return STUDENT_TEXT[text][("Hindi","Marathi","Hinglish").index(language)],LOCALES[language]
    if text.startswith(INTRO+"Lovely to meet you,"):
        prefix={"Hindi":"नमस्ते, मैं Aster Card Advisor से मीरा हूँ। ","Marathi":"नमस्कार, मी Aster Card Advisor मधून मीरा बोलतेय. ","Hinglish":"Hi, main Aster Card Advisor se Mira hoon. "}.get(language,INTRO)
        rest,locale=localized_discovery(text[len(INTRO):],language)
        return prefix+rest,locale
    if text.endswith(recovery.PAIR) and language in LOCAL_DISCOVERY:text=recovery.PAIR
    if text in recovery.PROMPTS:return recovery.local(text,language),LOCALES.get(language,"en-IN")
    phrases=[OPENING,*QUESTIONS.values()]
    if language in LOCAL_DISCOVERY and text.startswith("I think "):
        localized=frequent_local_pitch(text,language)
        if localized:return localized,LOCALES[language]
    if language in LOCAL_DISCOVERY:
        lang,translations=LOCAL_DISCOVERY[language]
        if text in LOCAL_EXTRA.get(language,{}):return LOCAL_EXTRA[language][text],lang
        if text.startswith("Lovely to meet you,") and "What matters most" in text:
            name=text.split("Lovely to meet you, ",1)[1].split("!",1)[0]
            prefix={"Hindi":f"{name}, आपसे मिलकर अच्छा लगा। ","Marathi":f"{name}, तुम्हाला भेटून आनंद झाला. ","Hinglish":f"{name}, aapse milkar achha laga. "}.get(language,"")
            return prefix+translations[2],lang
        if text.startswith("Got it,") and "Are you salaried" in text:return translations[3],lang
        if text in phrases:
            index=phrases.index(text)
            if index<len(translations):return translations[index],lang
        if text.startswith("I'm Mira, your credit card advisor.") and role_reply(language):return role_reply(language),lang
        if text.startswith("I'm here to help you find a credit card that suits you, but there's no pressure."):
            why={"Hindi":"मैं आपको सही क्रेडिट कार्ड चुनने में मदद करने के लिए हूँ। कोई दबाव नहीं है, हम किसी और विषय पर बात कर सकते हैं या रुक सकते हैं।","Marathi":"योग्य क्रेडिट कार्ड निवडायला मदत करणं हे माझं काम आहे. कोणताही दबाव नाही, आपण दुसऱ्या विषयावर बोलू शकतो किंवा थांबू शकतो.","Hinglish":"Main aapko sahi credit card choose karne mein help karne ke liye hoon. Koi pressure nahi, hum kisi aur topic par baat kar sakte hain."}.get(language)
            if why:return why,lang
    return text,LOCALES.get(language,"en-IN")

STIPEND="Thanks. Do you receive a stipend?"
AMOUNT="Got it. How much is your monthly stipend?"
STUDENT_TEXT={
 STIPEND:("धन्यवाद। क्या आपको स्टाइपेंड मिलता है?","धन्यवाद. तुम्हाला स्टायपेंड मिळतं का?","Thanks. Kya aapko stipend milta hai?"),
 AMOUNT:("ठीक है। आपको हर महीने कितना स्टाइपेंड मिलता है?","समजलं. दर महिन्याला किती स्टायपेंड मिळतं?","Got it. Aapka monthly stipend kitna hai?")}
def stipend_answer(text):
    t=normalize_digits(text).strip(" .!।").replace("’","'")
    if "?" in t or re.search(r"annual|yearly|per year|सालाना|वार्षिक",t):return {}
    if re.search(r"\b(?:skip|private|prefer not|rather not)\b|नहीं बताना|सांगायचं नाही",t):return {"stipend":"declined"}
    if re.search(r"\b(?:no|none|nope|don't|do not|nahi|nahin|nhi|zero)\b|नही|नहीं|नाही",t):return {"stipend":"no"}
    amount=recover_profile("income",text)
    if "income" in amount:return {"stipend":"yes" if amount["income"] else "no","stipend_amount":amount["income"]}
    if re.fullmatch(r"\d{1,3}",t):return {"stipend":"yes" if int(t) else "no","stipend_amount":int(t)}
    if re.search(r"\b(?:yes|yeah|yep|haan|han|i do)\b|हाँ|हां|मिलता है|होय|^हो$|मिळतं",t):return {"stipend":"yes"}
    return {}
