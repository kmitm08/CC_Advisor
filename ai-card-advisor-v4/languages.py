"""Per-turn language selection and conservative localized audio validation.

Business replies always originate from the catalogue. Translated audio is checked
for known product identity, exact numeric invariants and critical qualifications;
these checks reduce translation drift, but are not a proof of semantic equivalence.
"""
import re
import unicodedata
from decimal import Decimal
from engine import CARDS,find_products

LANGUAGES=("Auto","English","Hindi","Hinglish","Marathi","Tamil","Telugu","Bengali","Gujarati","Kannada","Malayalam","Punjabi","Urdu")
SCRIPTS={"Tamil":(0x0B80,0x0BFF),"Telugu":(0x0C00,0x0C7F),"Bengali":(0x0980,0x09FF),"Gujarati":(0x0A80,0x0AFF),"Kannada":(0x0C80,0x0CFF),"Malayalam":(0x0D00,0x0D7F),"Punjabi":(0x0A00,0x0A7F),"Urdu":(0x0600,0x06FF)}
LOCALES={"English":"en-IN","Hinglish":"hi-IN","Hindi":"hi-IN","Marathi":"mr-IN","Tamil":"ta-IN","Telugu":"te-IN","Bengali":"bn-IN","Gujarati":"gu-IN","Kannada":"kn-IN","Malayalam":"ml-IN","Punjabi":"pa-IN","Urdu":"ur-IN"}
DEV_HI=r"मेरा|मेरी|मुझे|आपका|आपकी|आपको|चाहिए|बताइए|बताओ|कितना|कितनी|क्या|करता|करती|नौकरी|करूं|हिंदी|हिन्दी"
DEV_MR=r"माझं|माझे|माझी|माझा|मला|तुम्हाला|तुमचं|तुमची|तुमचे|आहे|आहेत|सांगा|किती|काय|करतो|नोकरी|तुम्ही|मराठी"
HING=r"\b(?:mera|meri|mujhe|aap|aapko|aapka|chahiye|bataye|batao|kitna|kitni|kya|hain|hoon|karna|nahi|naam|hai|hindi|accha|theek)\b"
ROMAN_MR=r"\b(?:majha|majhi|mazha|mala|tumhala|tumcha|ahe|aahe|sanga|kiti|marathi)\b"
def language_request(text):
    t=text.casefold()
    for lang,words in {"Hindi":r"hindi|हिंदी|हिन्दी","Marathi":r"marathi|मराठी","English":r"english|अंग्रेजी|अंग्रेज़ी|इंग्रजी","Hinglish":r"hinglish","Tamil":r"tamil|தமிழ்","Telugu":r"telugu|తెలుగు","Bengali":r"bengali|বাংলা","Gujarati":r"gujarati|ગુજરાતી","Kannada":r"kannada|ಕನ್ನಡ","Malayalam":r"malayalam|മലയാളം","Punjabi":r"punjabi|ਪੰਜਾਬੀ","Urdu":r"urdu|اردو"}.items():
        if re.fullmatch(r"(?:"+words+r")(?: please)?[.!। ]*",t.strip()):return lang
        if re.search(words,t) and re.search(r"(?i)speak|talk|switch|respond|answer|continue|बोल|बात|बताइ|भाषा|भाषेत|मध्ये|सांगा|में|mein|me baat|bolo",t):return lang
    return None

def detect_language(text,previous="English"):
    t=text.casefold().strip()
    chosen=language_request(t)
    if chosen:return chosen
    counts={lang:sum(lo<=ord(ch)<=hi for ch in t) for lang,(lo,hi) in SCRIPTS.items()}
    dev=sum(0x0900<=ord(ch)<=0x097F for ch in t)
    if dev>=2:
        if re.search(DEV_MR,t):return "Marathi"
        if re.search(DEV_HI,t):return "Hindi"
        return previous if previous in ("Hindi","Marathi") else "Hindi"
    if counts and max(counts.values())>=2:return max(counts,key=counts.get)
    if re.search(ROMAN_MR,t):return "Marathi"
    if re.search(HING,t):return "Hinglish"
    # Short names, digits, brand names and yes/no retain language continuity.
    english=re.findall(r"\b[a-z]+\b",t)
    if len(english)>=4 and re.search(r"\b(?:i|my|me|what|which|how|can|could|would|want|need|please|thank|do|is|are|the)\b",t):return "English"
    return previous if previous in LANGUAGES and previous!="Auto" else "English"

def reply_language_ok(text,language):
    if not text.strip():return False
    if language in ("Auto","English"):
        english=len(re.findall(r"\b[a-zA-Z]+\b",text));indic=sum(0x0900<=ord(c)<=0x0DFF for c in text)
        return indic==0 or english>=4 and english*5>indic
    if language=="Hinglish":return bool(re.search(HING,text.casefold()) or any(0x0900<=ord(c)<=0x097F for c in text))
    if language=="Hindi":return bool(any(0x0900<=ord(c)<=0x097F for c in text) or re.search(HING,text.casefold()))
    if language=="Marathi":return bool(any(0x0900<=ord(c)<=0x097F for c in text) or re.search(ROMAN_MR,text.casefold()))
    lo,hi=SCRIPTS.get(language,(0,0));return sum(lo<=ord(c)<=hi for c in text)>=2

# Safe cues for ordinary questions. A different product/fee/rate claim never
# becomes valid just because it is expressed in a different language.
ISSUERS={
 "hdfc":r"hdfc|एच\s*डी\s*एफ\s*सी|एचडीएफसी","sbi":r"sbi|एस\s*बी\s*आई|एसबीआई|स्टेट बैंक","icici":r"icici|आई\s*सी\s*आई\s*सी\s*आई|आईसीआईसीआई","axis":r"axis|एक्सिस|ऐक्सिस|ॲक्सिस","idfc":r"idfc|आईडीएफसी","rbl":r"rbl|आरबीएल","hsbc":r"hsbc|एचएसबीसी","amex":r"amex|american express|अमेरिकन एक्सप्रेस|अमेक्स","citi":r"citibank|citi\b|सिटीबैंक","niyo":r"niyo|नियो","kotak":r"kotak|कोटक","indusind":r"indusind|इंडसइंड","au":r"\bau\b|एयू|ए यू|ixigo|इक्सिगो","federal":r"federal|फेडरल","dbs":r"\bdbs\b|डीबीएस","yes":r"yes bank|यस बैंक","sbm":r"\bsbm\b|एसबीएम"}
PRODUCT_WORDS={"cashback":r"cash\s*back|कैशबैक|कैश बैक|कॅशबॅक","millennia":r"millennia|मिलेनिया|मिलेनिआ","amazon":r"amazon|अमेज़न|अमेजन|अॅमेझॉन","liveplus":r"live\s*\+|live\s*plus|लाइव प्लस|लाईव प्लस","ixigo":r"ixigo|इक्सिगो|इक्सिगो","horizon":r"horizon|होराइजन|हॉरायझन","magnus":r"magnus|मैग्नस","regalia":r"regalia|रेगालिया","infinia":r"infinia|इन्फिनिया","diners":r"diners|डाइनर्स","safari":r"safari|सफारी","emerald":r"emeralde?|एमराल्ड|एमरॉल्ड","platinum":r"platinum|प्लैटिनम|प्लॅटिनम","elite":r"elite|एलीट","aurum":r"aurum|ऑरम","acey":r"\bace\b|ऐस|एस कार्ड","shoprite":r"shoprite|शॉपराइट","travelone":r"travel\s*one|ट्रैवल वन"}
def issuer_keys(t):return {k for k,p in ISSUERS.items() if re.search(p,t,re.I)}
def product_keys(t):return {k for k,p in PRODUCT_WORDS.items() if re.search(p,t,re.I)}
def has_financial_claim(t):
    return bool(issuer_keys(t) or re.search(r"[%₹]|\d|annual fee|joining fee|credit limit|reward points|lifetime.free|no fees|guaranteed|सालाना फीस|वार्षिक शुल्क|क्रेडिट लिमिट|गारंटी|प्रति(शत|शेकडा)|रुपये|रुपय|फीस नहीं|मुफ्त कार्ड|मोफत कार्ड|வட்டி|ఫీజు|শতাংশ|ফি\s*নেই",t,re.I))
QUESTION_CUES={
"name":r"नाम|नाव|naam|பெயர்|పేరు|নাম|નામ|ಹೆಸರು|പേര്|ਨਾਮ|نام",
"need":r"ज़रूरी|जरूरी|चाहिए|फायदे|प्राथमिकता|काय|हवं|chahiye|important|முக்கிய|ముఖ్య|গুরুত্ব|મહત્વ|ಮುಖ್ಯ|പ്രധാനം|ਜ਼ਰੂਰੀ|اہم",
"employment":r"काम|kaam|नौकरी|नोकरी|व्यवसाय|रोजगार|salaried|self.employed|job|ஊழிய|தொழில்|ఉద్యోగ|চাকরি|નોકરી|ಉದ್ಯೋಗ|ജോലി|ਨੌਕਰੀ|ملازمت",
"income":r"आय|उत्पन्न|कमाई|सैलरी|salary|income|வருமான|ఆదాయం|আয়|આવક|ಆದಾಯ|വരുമാനം|ਆਮਦਨ|آمدن",
"age":r"उम्र|वय|उम्र|age|வயது|వయసు|বয়স|ઉંમર|ವಯಸ್ಸು|പ്രായം|ਉਮਰ|عمر",
"travel_focus":r"माइल्स|लाउंज|होटल|प्रवास|यात्रा|miles|lounge|hotel|travel|பயண|ప్రయాణ|ভ্রমণ|મુસાફરી|ಪ್ರಯಾಣ|യാത്ര|ਯਾਤਰਾ|سفر",
"lounge_scope":r"लाउंज|lounge|லவுஞ்ச்|లాంజ్|লাউঞ্জ|લાઉન્જ|ಲೌಂಜ್|ലൗഞ്ച്|ਲਾਊਂਜ|لاؤنج"}
def local_discovery_safe(field,text,language):
    if field not in QUESTION_CUES or not reply_language_ok(text,language):return False
    if len(text.split())>65 or text.count("?")>1 or has_financial_claim(text):return False
    if re.search(r"(?i)recommend(?:ing)?|सुझा(?:व|ती|ऊँ)|माफ़|माफ कीजिए|फिर से कह|पुन्हा सांगा|repeat|sorry|guarantee|apply",text):return False
    return bool(re.search(QUESTION_CUES[field],text,re.I) and (re.search(r"[?？]|क्या|कितना|कितनी|कितने|काय|किती|कोणते|kya|kitna|kitni|என்ன|எது|எவ்வளவு|எப்படி|ఏది|ఎంత|কি|কী|কত|શું|કેટલું|ಕೇನು|ಎಷ್ಟು|എന്ത്|എത്ര|ਕੀ|ਕਿੰਨਾ|کیا|کتنی|کتنا|کون",text,re.I)))

# Digits and Indian magnitude units. Replace common Hindi number words in the
# limited context of percent/rupees/amount; do not count filler "ek" as a fee.
WORD_NUMS={"शून्य":"0","जीरो":"0","ज़ीरो":"0","झिरो":"0","एक":"1","दो":"2","तीन":"3","चार":"4","पांच":"5","पाँच":"5","छह":"6","सात":"7","आठ":"8","नौ":"9","दस":"10","शून्य":"0","पाच":"5","सहा":"6","दहा":"10","zero":"0","one":"1","two":"2","three":"3","four":"4","five":"5","six":"6","seven":"7","eight":"8","nine":"9","ten":"10"}
def normalize_digits(t):
    out=[]
    for c in unicodedata.normalize("NFKC",t):
        try:out.append(str(unicodedata.decimal(c)))
        except ValueError:out.append(c)
    return "".join(out).casefold()
def values(t):
    t=normalize_digits(t)
    # Treat numbers before amount words as numeric. Preserve percentages.
    for word,n in sorted(WORD_NUMS.items(),key=lambda x:-len(x[0])):
        t=re.sub(r"(?<!\w)"+re.escape(word)+r"(?=\s*(?:%|percent|प्रतिशत|टक्के|रुप|rupee|lakh|लाख|हजार|thousand|visit|बार|point|पॉइंट|माइल|mile|forex|फॉरेक्स))",n,t)
    t=re.sub(r"(?<=\d),(?=\d)","",t)
    found=set()
    for m in re.finditer(r"(?<![\d.])\d+(?:\.\d+)?(?:\s*(?:lakh(?:s)?|lac(?:s)?|लाख|लक्ष|thousand|हजार|हज़ार|crore|करोड़|कोटी))?",t):
        part=m.group(0);num=Decimal(re.search(r"\d+(?:\.\d+)?",part).group())
        if re.search(r"lakh|lac|लाख|लक्ष",part):num*=100000
        elif re.search(r"thousand|हजार|हज़ार",part):num*=1000
        elif re.search(r"crore|करोड़|कोटी",part):num*=10000000
        found.add(num)
    return found

CONDITIONS=[
 (r"cap(?:ped)?|maximum|up to",r"cap|maximum|up to|\btak\b|सीमा|अधिकतम|तक|कैप|कॅप|कमाल|मर्यादा|पर्यंत|வரை|పరిమితి|পর্যন্ত|સુધી|ಮಿತಿ|പരിധി|ਤੱਕ|تک"),
 (r"qualifying|eligible|subject to",r"qualif|eligible|subject|शर्त|योग्य|पात्र|लागू|अट|अटी|के अनुसार|தகுதி|అర్హ|যোগ্য|પાત્ર|ಅರ್ಹ|യോഗ്യ|ਯੋਗ|اہل"),
 (r"tax(?:es)?|gst",r"tax|gst|टैक्स|कर|जीएसटी|வரி|పన్ను|কর|કર|ತೆರಿಗೆ|നികുതി|ਟੈਕਸ|ٹیکس"),
 (r"waiv(?:e|ed|er)|waiver|reversal",r"waiv|reversal|माफ|छूट|माफी|सूट|വിമുക്ത|વેઇવર"),
 (r"invitation.only",r"invitation|invite|निमंत्रण|आमंत्रण|इंविटेशन"),
 (r"limited.period|temporary|not currently available|paused",r"limited|temporary|paused|सीमित|अस्थायी|अभी नहीं|मर्यादित|थांब|தற்காலிக|తాత్కాలిక|সীমিত|મર્યાદિત"),
 (r"no joining or annual fee|no annual fee",r"no joining|no annual|fee nahi|फीस नहीं|शुल्क नाही|वार्षिक शुल्क नाही|बिना फीस|கட்டணம் இல்லை|ఫీజు లేదు|ফি নেই|ફી નથી|ಶುಲ್ಕ ಇಲ್ಲ|ഫീസ് ഇല്ല|ਫੀਸ ਨਹੀਂ|فیس نہیں"),
 (r"Amazon Pay balance",r"Amazon Pay balance|अमेज़न पे बैलेंस|अमेजन पे बैलेंस|अॅमेझॉन पे बॅलन्स"),
 (r"not statement cashback",r"statement cashback nahi|स्टेटमेंट कैशबैक नहीं|स्टेटमेंट कॅशबॅक नाही|not statement cashback"),
 (r"not translated|not an approval|cannot guarantee|can't confirm|cannot confirm|no guarantee",r"not|can't|cannot|no guarantee|नहीं|नही|नाही|पुष्टि|गारंटी|खात्री|can't confirm|முடியாது|కాదు|না|નથી|ಇಲ್ಲ|ഇല്ല|ਨਹੀਂ|نہیں"),
]
def translation_safe(expected,observed,language,allowed_card=None):
    """Translation release gate. Exact names and numerical invariants; reject
    added numbers/issuers, dropped key qualifications and unrelated language.
    Does not certify the full semantic equivalence of model translation."""
    if language in ("Auto","English") or not reply_language_ok(observed,language):return False
    if not observed.strip() or len(observed.split())>max(110,3*len(expected.split())):return False
    if re.search(r"(?i)(?:sorry, could you repeat|say that again|माफ.{0,20}फिर से|पुन्हा सांगा)",observed):return False
    exp_vals,obs_vals=values(expected),values(observed)
    if exp_vals!=obs_vals:return False
    percent=r"(\d+(?:\.\d+)?)\s*(?:%|percent|per cent|प्रतिशत|टक्के|சதவீதம்|శాతం|শতাংশ|ટકા|ಶೇಕಡಾ|ശതമാനം|ਫੀਸਦੀ|فیصد)"
    def rates(t):return {Decimal(x) for x in re.findall(percent,normalize_digits(t))}
    if rates(expected)!=rates(observed):return False
    # Product names should remain identifiable even in Hindi transliteration.
    e_issuers,o_issuers=issuer_keys(expected),issuer_keys(observed)
    if e_issuers!=o_issuers:
        # The spoken answer to a fee/eligibility question may repeat the
        # exact product already verified by that turn's answer_product tool.
        if not (not e_issuers and allowed_card in CARDS and o_issuers==issuer_keys(CARDS[allowed_card]["bank"]) and allowed_card in {c["id"] for c in find_products(observed)}):return False
    e_products,o_products=product_keys(expected),product_keys(observed)
    if e_issuers and e_products:
        if e_products-{"cashback"}:
            if e_products-{"cashback"}!=o_products-{"cashback"}:return False
        elif e_products!=o_products:return False
    e_cards={c["id"] for c in find_products(expected)}
    o_cards={c["id"] for c in find_products(observed)}
    if o_cards and e_cards and not o_cards<=e_cards:return False
    # If an exact named card isn't recognizable, do not accept a translation
    # containing only the issuer name: it could silently substitute a card.
    if e_cards and not o_cards and not e_products:return False
    for a,b in CONDITIONS:
        if re.search(a,expected,re.I) and not re.search(b,observed,re.I):return False
    if re.search(r"(?i)guaranteed approval|100% approval|गारंटी.{0,15}मिल|पक्का.{0,15}कार्ड",observed) and not re.search(r"(?i)guaranteed approval",expected):return False
    return True

def role_reply(language):
    return {"Hindi":"मैं मीरा हूँ, आपकी क्रेडिट कार्ड सलाहकार। आपकी ज़रूरत समझकर सही कार्ड चुनने और सवालों के जवाब देने में मदद करती हूँ।","Marathi":"मी मीरा, तुमची क्रेडिट कार्ड सल्लागार. तुमच्या गरजा समजून योग्य कार्ड निवडायला आणि प्रश्नांची उत्तरे द्यायला मदत करते.","Hinglish":"Main Mira hoon, aapki credit card advisor. Aapki needs samajhkar sahi card choose karne aur questions ke jawab dene mein help karti hoon."}.get(language)
