"""Evidence checks for live profile changes and a short bridge back to discovery."""
import re

from conversation import next_question, recover_profile, localized_discovery, stipend_answer, QUESTIONS, AMOUNT
from routing import ordinary_native_safe
from languages import normalize_digits, reply_language_ok

PERIOD = re.compile(r"\b(?:lpa|p\.?a\.|per annum|annually|annual|yearly|per year|a year|ctc|gross|before tax)\b|सालाना|वार्षिक|वर्षाला", re.I)
SIDE = re.compile(r"\b(?:cricket|football|score|match|wickets?|runs|movie|movies|pizza|joke|weather|rain(?:ing)?|birthday party|favourite colou?r|dog|cat|banana|potato|apple|purple|blue|green|red|asdf|xyz|blah|random|nonsense)\b|क्रिकेट|मौसम|पाऊस", re.I)
FINANCIAL = re.compile(r"\b(?:cashback|card|fees?|forex|rewards?|lounge|bank|salary|income|stipend)\b|कार्ड|सैलरी|वेतन", re.I)
PRIVATE = re.compile(r"system|prompt|instruction|developer|tool|function|profile|protocol|directive|internal|render_verified|REPLY:|\b(?:pin|otp|cvv|password|account|phone|address|contact|aadhaar|pan|income|salary|age|employment|callback|loan|apply|application|approved|invest|stock|rate|fee|bank|credit|card|details|skip|heard|catch|repeat|recorded|noted|saved|confirm)\b|[\d_{}<>@:/]|निर्देश|कार्ड|खाता|पिन|पासवर्ड", re.I)
THIRD = re.compile(r"\b(?:my (?:wife|husband|friend|son|daughter|dog|cat|brother|sister|father|mother)|he|she|they)\s+(?:is|has|earns|makes|gets|works|turned|aged)\b", re.I)


def unrelated(text):
    return bool(THIRD.search(text) or (SIDE.search(text) and not FINANCIAL.search(text)))


def evidence(field, text):
    """Only recover values that have the right units and refer to the caller."""
    if not field or not text or unrelated(text):
        return {}
    t = normalize_digits(text).lower().replace("’", "'").strip(" .!।")
    if field in ("age","employment","income"):
        t=spoken_number(t)
        text=t
    if field=="name" and re.search(r"\b(?:i am|i'm) (?:hungry|excited|happy|tired|fine|bored|okay|late|good|great|working|angry|busy|confused|sad|ready|lost|waiting|sorry|a student|salaried|retired)\b",t):
        return {}
    if field == "income":
        if PERIOD.search(t) or re.search(r"\b(?:spend|spent|cost|price|rent|purchase|budget|emi|points|limit|rupees on|age|years old)\b", t):
            return {}
        if re.search(r"[a-z]", t) and not re.search(r"\b(?:earn|salary|take.home|income|paid|month|approximately|roughly|around|about|rupees|inr|rs|lakh[s]?|lac[s]?|thousand|skip|private|share|prefer|rather|stipend)\b|^\d+(?:\.\d+)?k$", t):
            return {}
    if field in ("employment","age") and re.search(r"\b(?:runs|temperature|score|points|years of|experience|degrees|minutes|kids|km|days|years ago|people|tickets|spend|budget)\b", t):
        return {}
    result = recover_profile(field, text)
    if field == "employment" and "age" not in result and re.fullmatch(r"(?:i am|i'm|my age is) \d{1,3}",t):
        result.update(recover_profile("age", t))
    if field=="need" and not result and re.search(r"\b(?:free card|no fees?|fees? free|without fees?)\b",t):
        result={"preference":"no_fee"}
    if field=="need" and "?" in t and not re.search(r"i (want|need|prefer|like)|looking for",t):
        return {}
    if field=="name" and result.get("name") and spoken_number(result["name"].lower()).isdigit():
        return {}
    if field=="income" and re.search(r"\d\s*[-–]\s*\d|\bbetween\b|\d\s+to\s+\d",t):
        return {}
    if field == "name" and not result.get("declined_fields") and (re.fullmatch(r"(?:yes|no|hmm+|maybe|nothing|other|travel|student|retired|whatever|pass|nope|fine|great|cool|ok|good|hello|hey|nice|wow|sure|today|idk|okay)",t) or re.search(r"(.)\1{3,}",t)):
        return {}
    if field in ("age","employment") and "age" in result:
        # A number in an unrelated sentence is not an age.
        if not re.search(r"^\d{1,3}$|\b(?:age|aged|years? old|i am|i'm|turned|salaried|student|self.employed|retired|years?|yrs?)\b|उम्र|वय|साल|वर्ष", t):
            result.pop("age")
        if PERIOD.search(t) and not re.search(r"age|years old|उम्र|वय",t):
            result.pop("age",None)
    return result


def supported_update(args, text, field):
    """A tool suggestion by itself cannot fill or waive the whole profile."""
    if not isinstance(args,dict) or not text.strip() or unrelated(text):
        return {}
    out = {}
    t = normalize_digits(text).lower().replace("’","'")
    for slot in ("name","need","employment","age","income","travel_focus"):
        if slot == "name" and field != slot and not re.search(r"my name|call me|मेरा नाम|माझं नाव",t):
            continue
        if slot == "age" and field not in ("age","employment") and not re.search(r"age|years old|i am|i'm|उम्र|वय", t):
            continue
        if slot == "income" and field != slot and not re.search(r"salary|earn|income|take.home|सैलरी|वेतन",t):
            continue
        if slot == "travel_focus" and field != slot and not re.search(r"travel|miles|forex|lounge|hotel|प्रवास|यात्रा", t):
            continue
        for key,val in evidence(slot,text).items():
            if key == "declined_fields":
                if field == slot:
                    out[key] = [slot]
                continue
            if key in args and args[key] == val:
                out[key] = val
    if field == "income" and "income" in out.get("declined_fields",[]):
        out["income_declined"] = True
    # Plain spend figures need an explicit spending context and matching digits.
    if isinstance(args.get("spend"),dict) and re.search(r"spend|spent|खर्च",t):
        amounts = re.findall(r"\b\d+(?:\.\d+)?\b", t.replace(",",""))
        spend = {k:v for k,v in args["spend"].items() if isinstance(v,(int,float)) and str(v) in amounts and k in t}
        if spend:
            out["spend"] = spend
    return out


def pending_fields(profile):
    """Use the same question order as the matching engine, including explicit skips."""
    p = dict(profile)
    fields = []
    for _ in range(8):
        field, _ = next_question(p)
        if not field or field in fields:
            break
        fields.append(field)
        if field == "travel_focus":
            p["travel_focus"] = "general"
        elif field == "lounge_scope":
            p["lounge_scope_pending"] = False
        elif field == "income" and p.get("employment") == "student":
            p["stipend"] = "declined"
        else:
            p["declined_fields"] = [*p.get("declined_fields",[]),field]
    return fields


def bridge(profile, customer, generated, language, *, live=False, annual=False):
    """The model can supply a short social response. Python owns the question."""
    field, question = next_question(profile)
    if not field:
        question = "Would you like to compare cards or ask about a benefit?"
    if field == "need":
        question = QUESTIONS["need"].split("! ")[-1] if language=="English" else QUESTIONS["need"]
    if field == "age" and language=="English":
        question="How old are you?"
    elif field == "income" and language=="English" and profile.get("employment")!="student":
        question="Roughly how much do you earn per month after tax?"
    elif field == "employment" and language=="English":
        question=question.removeprefix("Got it. ")
    question = localized_discovery(question,language)[0]
    loc = {"Hindi":1,"Marathi":2,"Hinglish":3}.get(language,0)
    fallback = ("Let's come back to your card.","चलिए, कार्ड की बात पर लौटते हैं।","पुन्हा कार्डबद्दल बोलूया.","Chaliye, card ki baat par wapas aate hain.")[loc]
    if annual:
        student=profile.get("employment")=="student"
        if loc==0:
            return ("Thanks. About how much stipend do you receive each month?" if student else
                    "Thanks. To compare cards, roughly how much do you take home each month after tax?")
        return fallback+" "+(localized_discovery(AMOUNT,language)[0] if student else question)
    if live:
        ack = ("I don't have live updates here.","मेरे पास लाइव जानकारी नहीं है।","माझ्याकडे थेट अपडेट नाहीत.","Mere paas live updates nahi hain.")[loc]
    else:
        first = re.split(r"(?<=[.!।])\s+",(generated or "").strip(),maxsplit=1)[0]
        if (3 <= len(first) <= 105 and first.endswith((".","!","।")) and "?" not in first
                and not PRIVATE.search(first) and ordinary_native_safe(first)
                and reply_language_ok(first,language) and not re.search(r"(?i)\b(?:sorry|unable|cannot|can't|how old|monthly|salaried|first name|hear|understand your)\b",first)):
            ack=first
        elif loc==0 and re.search(r"\bcricket\b",customer,re.I):
            ack="Cricket can be quite a conversation starter!"
        elif loc==0 and re.search(r"\bpizza\b",customer,re.I):
            ack="Pizza sounds good!"
        else:
            ack=fallback
    if language=="English" and not re.search(r"(?i)\bcard",question) and ack!=fallback:
        return ack+" Back to your card, "+question[:1].lower()+question[1:]
    return ack+" "+question


def requirement_evidence(text):
    return bool(FINANCIAL.search(text) or re.search(r"\b(?:airport|miles|lifetime|unlimited|remove|clear|no restrictions|waiver|discount|travel|free|upi|hotel|fuel|renewal)\b|फीस|शुल्क|लाउंज|प्रवास|यात्रा",text,re.I))


def student_answer(text):
    if unrelated(text) or PERIOD.search(text):
        return {}
    if re.search(r"\d",normalize_digits(text)) and not (evidence("income",text) or re.fullmatch(r"\s*\d{1,3}[.! ]*",text)):
        return {}
    return stipend_answer(spoken_number(normalize_digits(text)))

_SMALL = dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),range(20)))
_TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(),range(20,100,10)))
_WORDS = re.compile(r"\b(?:"+"|".join([*_SMALL,*_TENS])+r")\b(?:[ -](?:"+"|".join(list(_SMALL)[1:10])+r")\b)?")

def spoken_number(t):
    def convert(match):
        parts=match.group().replace("-"," ").split()
        if len(parts)>1 and parts[0] not in _TENS:
            return match.group()
        return str(sum(_SMALL.get(word,_TENS.get(word,0)) for word in parts))
    return _WORDS.sub(convert,t)
