"""Deterministic, auditable credit-card business logic. Real products from a dated official-source snapshot; no bank underwriting."""
import json
import math
import re
import unicodedata
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

CATALOGUE = json.loads((Path(__file__).parent / "catalogue.json").read_text())
CARDS = {c["id"]: c for c in CATALOGUE["cards"]}
CATEGORIES = ("online", "groceries", "dining", "travel", "other", "utility")
PREFERENCES = ("cashback", "travel", "no_fee", "balanced", "upi", "amazon", "utility", "fuel")
PROFILE_FIELDS = ("name", "age", "age_range", "travel_focus", "income", "income_declined", "declined_fields", "employment", "preference", "spend", "focus", "requirements")
REQUIREMENT_LABELS = {
    "unlimited_international_lounge":"Unlimited international lounge access",
    "unlimited_domestic_lounge":"Unlimited domestic lounge access",
    "unlimited_global_lounge":"Unlimited domestic and international lounge access",
    "international_lounge":"International airport lounge access",
    "airport_lounge":"Airport lounge access (conditional benefits acceptable)",
    "domestic_lounge":"Domestic airport lounge access (conditional benefits acceptable)",
    "hotel_loyalty":"Hotel loyalty benefits or status",
    "airline_miles":"Airline miles programme",
    "zero_forex":"Zero forex markup",
    "upi_merchant":"Credit card UPI merchant payments",
    "lifetime_free":"No joining or annual fee (not promotional)",
    "statement_cashback":"Statement cashback (not points or wallet balance)",
    "statement_redemption":"Points redeemable against statement",
    "amazon_pay_balance":"Amazon Pay balance rewards",
    "uncapped_rewards":"No advertised earning cap (reward currency may differ)",
    "uncapped_cashback":"Uncapped statement cashback",
    "travel_booking_discounts":"Travel booking discounts",
    "secured_card":"Secured / FD-backed credit card",
    "business_card":"Business credit card",
    "fuel_rewards":"Dedicated fuel rewards",
    "other":"Other specific benefit not mapped in catalogue"
}
PERSONAS = {
    "digital": {"age": 29, "income": 80000, "employment": "salaried", "preference": "cashback",
                "spend": {"online": 15000, "groceries": 6000, "dining": 3000, "travel": 2000, "other": 4000}},
    "travel": {"age": 36, "income": 180000, "employment": "salaried", "preference": "travel",
               "spend": {"online": 7000, "groceries": 4000, "dining": 10000, "travel": 30000, "other": 8000}},
    "premium": {"age":35,"income":310000,"employment":"salaried","preference":"travel","spend":{"travel":85000,"online":20000,"other":20000},
                "requirements":{"must_have":["unlimited_international_lounge","hotel_loyalty"]}},
    "gap": {"preference":"travel","requirements":{"must_have":["unlimited_global_lounge","lifetime_free","hotel_loyalty"]}},
    "budget": {"age": 25, "income": 32000, "employment": "salaried", "preference": "no_fee",
               "spend": {"online": 3000, "groceries": 3500, "dining": 1000, "travel": 500, "other": 2000}},
}
def number(value, field, upper):
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not 0 <= value <= upper or not math.isfinite(value):
        raise ValueError(f"{field} must be a number between 0 and {upper}")
    return round(value, 2)
def clean_name(value):
    if not isinstance(value,str): raise ValueError("Enter a first name, not contact details.")
    value=unicodedata.normalize("NFC",value.strip())
    if not (1<=len(value)<=40 and value[0].isalpha() and all(c.isalpha() or unicodedata.category(c).startswith("M") or c in " .'-’" for c in value)):
        raise ValueError("Enter a first name using letters, not contact details.")
    return value
def merge_profile(previous, update):
    if not isinstance(update, dict):
        raise ValueError("Profile must be an object")
    result = dict(previous)
    if "declined_fields" in update:
        fields=update["declined_fields"]
        if not isinstance(fields,list) or any(f not in ("name","need","employment","age","income") for f in fields):
            raise ValueError("Invalid declined profile field.")
        result["declined_fields"]=list(dict.fromkeys([*result.get("declined_fields",[]),*fields]))
    if update.get("name") is not None:
        result["name"]=clean_name(update["name"])
    if "income_declined" in update:
        if not isinstance(update["income_declined"],bool): raise ValueError("Income declined must be true or false.")
        if update["income_declined"] and "income" not in result:
            result["income_declined"]=True
    for key in ("age", "income"):
        if key in update and update[key] is not None:
            v = number(update[key], key, 120 if key == "age" else 10_000_000)
            if key == "age" and v != int(v):
                raise ValueError("Age must be a whole number")
            result[key] = int(v) if key == "age" else v
            if key=="income": result.pop("income_declined",None)
    if update.get("age") is not None:result.pop("age_range",None)
    if "age_range" in update:
        ar=update["age_range"]
        if not isinstance(ar,list) or len(ar)!=2 or any(isinstance(v,bool) or not isinstance(v,int) for v in ar) or not 0<=ar[0]<=ar[1]<=120:raise ValueError("Invalid approximate age range.")
        result["age_range"]=ar;result.pop("age",None)
    if "travel_focus" in update:
        if update["travel_focus"] not in ("miles","lounges","forex","hotel","domestic","international","general"):raise ValueError("Invalid travel priority.")
        result["travel_focus"]=update["travel_focus"]
    if "employment" in update and update["employment"] is not None:
        if update["employment"] not in ("salaried", "self_employed", "student", "retired", "other"):
            raise ValueError("Invalid employment category")
        result["employment"] = update["employment"]
    if "preference" in update and update["preference"] is not None:
        if update["preference"] not in PREFERENCES:
            raise ValueError("Invalid card preference")
        result["preference"] = update["preference"]
    if "focus" in update:
        if not isinstance(update["focus"],list) or any(k not in CATEGORIES for k in update["focus"]):raise ValueError("Invalid spending focus.")
        result["focus"]=list(dict.fromkeys(update["focus"]))
    if "spend" in update and update["spend"] is not None:
        if not isinstance(update["spend"], dict):
            raise ValueError("Spend must be an object")
        spend = dict(result.get("spend", {}))
        for cat in CATEGORIES:
            if cat in update["spend"] and update["spend"][cat] is not None:
                spend[cat] = number(update["spend"][cat], cat, 10_000_000)
        result["spend"] = spend
    if "declined_fields" in result:
        result["declined_fields"]=[f for f in result["declined_fields"] if not (f in result or (f=="need" and result.get("preference")))]
    return result
def rounded(value):
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
def source_status(card):
    return {"card":card,"as_of":CATALOGUE["as_of"],"verification":"dated_official_source_snapshot",
            "note":"Answer with the verified product figures and conditions; links support the answer. Not a live fetch; individual offers can change."}
def calculate_rewards(card_id, buckets, prime=None, qualified_annual_spend=None):
    if card_id not in CARDS: raise ValueError("Select a known card.")
    card=CARDS[card_id]; rule=card.get("calculator")
    if rule is None:
        return {"status":"unsupported","card_id":card_id,"note":"No comparable cash estimate is implemented for this product. Explain published reward rates and conditions via answer_product; if an exact requested value remains unknown, offer a simulated specialist callback.","source":source_status(card)}
    if not isinstance(buckets,dict) or set(buckets)!=set(rule["buckets"]):
        return {"status":"needs_information","card_id":card_id,"required_buckets":rule["buckets"],
                "prime_required":bool(rule.get("requires_prime")),"note":"Provide a non-overlapping eligible monthly amount for every listed bucket; zero only if confirmed."}
    if rule.get("requires_prime") and not isinstance(prime,bool):
        return {"status":"needs_information","card_id":card_id,"required_buckets":rule["buckets"],"prime_required":True,"note":"Confirm whether the customer is an Amazon Prime member."}
    earned={}; raw={}
    for k,b in rule["buckets"].items():
        amount=Decimal(str(number(buckets[k],k,10_000_000)))
        rate=b.get("prime_rate",b["rate"]) if prime is True else b["rate"]
        raw[k]=amount*Decimal(str(rate))
        earned[k]=min(raw[k],Decimal(str(b["cap"]))) if "cap" in b else raw[k]
    total=sum(earned.values()); cap_hit=any(earned[k]<raw[k] for k in earned)
    if "shared_cap" in rule:
        group=sum(earned[k] for k in rule["shared_keys"])
        if group>rule["shared_cap"]: total-=group-Decimal(rule["shared_cap"]); cap_hit=True
    annual=total*12
    renewal=card["fee"]; waived=False
    if qualified_annual_spend is not None:
        q=number(qualified_annual_spend,"Qualified annual waiver spend",120_000_000)
        threshold=card.get("waiver")
        if threshold is not None and (q>threshold if card_id in ("hsbc_liveplus","axis_ace") else q>=threshold):
            renewal=0;waived=True
    note="Illustrative, based on user-confirmed non-overlapping eligible spend repeated for 12 periods; excludes taxes, transaction rounding, redemption fees, joining waivers, excluded purchases, and interest. No waiver assumed unless qualifying annual spend is explicitly confirmed. Not a guarantee."
    return {"status":"calculated","card_id":card_id,"unit":rule["unit"],"monthly_reward":rounded(total),
            "annual_reward":rounded(annual),"reward_cap_hit":cap_hit,"joining_fee":card["joining_fee"],"renewal_fee":renewal,
            "waiver_assumed":waived,"first_year_net_before_tax":rounded(annual-card["joining_fee"]) if card["joining_fee"] is not None else None,
            "renewal_net_before_tax":rounded(annual-renewal) if renewal is not None else None,"note":note,"as_of":CATALOGUE["as_of"],"official_url":card["official_url"]}
def eligibility(card, profile):
    age=profile.get("age"); rules=card.get("age_rules",{})
    ar=profile.get("age_range")
    if (age is not None and age<18) or (ar and ar[1]<18):
        return {"status":"not_eligible","reasons":["Under 18; no standard primary card recommendation."]}
    rule=rules.get(profile.get("employment")) or rules.get("all")
    if rule and ((age is not None and not rule[0]<=age<=rule[1]) or (ar and (ar[1]<rule[0] or ar[0]>rule[1]))):
        return {"status":"not_eligible","reasons":["Outside published age range for the supplied profile."]}
    income=profile.get("income")
    ir=card.get("income_rules",{}).get(profile.get("employment"))
    if ir and income is not None and (income<=ir["monthly"] if ir.get("strict") else income<ir["monthly"]):
        return {"status":"not_eligible","reasons":["Supplied approximate income is below the published indicative income criterion.",card["eligibility_note"]]}
    return {"status":"unknown","reasons":[card["eligibility_note"],"No underwriting or credit bureau check performed."]}
def normalize_requirements(args):
    """A full replacement of explicitly confirmed hard requirements.
    Controlled fields only; do not record unrelated personal or arbitrary free text."""
    if not isinstance(args,dict): raise ValueError("Requirements must be an object.")
    allowed={"must_have","max_joining_fee","max_annual_fee","issuer","product_id"}
    if any(k not in allowed for k in args): raise ValueError("Unknown requirement field.")
    result={}
    if "must_have" in args:
        features=args["must_have"]
        if not isinstance(features,list) or any(not isinstance(v,str) or v not in REQUIREMENT_LABELS for v in features) or len(features)>len(REQUIREMENT_LABELS):
            raise ValueError("Select recognized must-have benefits; use 'other' for an unmapped confirmed requirement.")
        result["must_have"]=list(dict.fromkeys(features))
    for k in ("max_joining_fee","max_annual_fee"):
        if k in args and args[k] is not None: result[k]=number(args[k],k,1_000_000)
    if args.get("issuer") is not None:
        if args["issuer"] not in {c["bank"] for c in CARDS.values()}: raise ValueError("Issuer is outside the supported catalogue; record 'other' if it is a strict requirement.")
        result["issuer"]=args["issuer"]
    if args.get("product_id") is not None:
        if args["product_id"] not in CARDS: raise ValueError("Named card outside catalogue; record 'other' if it is a strict requirement.")
        result["product_id"]=args["product_id"]
    return result

def check_requirements(card, requirements):
    """Positive evidence only: unknown attributes never count as satisfied."""
    checks=[]
    def add(label,status,evidence):
        checks.append({"requirement":label,"status":status,"evidence":evidence})
    for key in requirements.get("must_have",[]):
        label=REQUIREMENT_LABELS[key]
        if key=="lifetime_free":
            if card.get("fee_certainty")=="conditional" or card["fee"] is None or card["joining_fee"] is None:
                add(label,"unverified","Individual offer is promotional or exact fee is not confirmed.")
            elif card["fee"]==0 and card["joining_fee"]==0:
                add(label,"matched",card["fee_note"])
            else: add(label,"conflict",card["fee_note"])
        elif key in card.get("verified_capabilities",{}):
            add(label,"matched",card["verified_capabilities"][key])
        else:
            add(label,"unverified","This exact requirement is not confirmed in the curated product snapshot. It may or may not be available.")
    for field,attr,label in (("max_joining_fee","joining_fee","Maximum joining fee"),("max_annual_fee","fee","Maximum annual fee")):
        if field in requirements:
            limit=requirements[field]; value=card[attr]
            text=f"{label}: ₹{limit:,.0f} before taxes"
            if value is None or card.get("fee_certainty")=="conditional":
                add(text,"unverified",card["fee_note"])
            else: add(text,"matched" if value<=limit else "conflict",card["fee_note"])
    if "issuer" in requirements:
        add("Only "+requirements["issuer"],"matched" if card["bank"]==requirements["issuer"] else "conflict",card["bank"])
    if "product_id" in requirements:
        add("Only "+CARDS[requirements["product_id"]]["name"],"matched" if card["id"]==requirements["product_id"] else "conflict",card["name"])
    return checks

def recommend(profile):
    requirements=profile.get("requirements",{})
    has_requirements=bool(requirements.get("must_have") or any(k in requirements for k in ("max_joining_fee","max_annual_fee","issuer","product_id")))
    if not profile.get("preference") and not profile.get("spend") and not has_requirements:
        return {"status":"needs_information","missing":["preference, spending pattern or must-have benefit"],"cards":[]}
    spend=profile.get("spend",{}); total=sum(spend.values()); pref=profile.get("preference","balanced")
    rows=[]
    for c in CARDS.values():
        e=eligibility(c,profile); w=c["fit_weights"]
        fee_free=c["fee"]==0 and c["joining_fee"]==0 and c.get("fee_certainty")!="conditional"
        score=w.get(pref,0)*2
        if total: score+=sum(spend.get(k,0)/total*w.get(k,0) for k in CATEGORIES)*3
        elif profile.get("focus"):
            score+=3*sum(w.get(k,0) for k in profile["focus"])/len(profile["focus"])
        if pref=="travel" and profile.get("travel_focus"):
            priority=profile["travel_focus"]
            caps=c.get("verified_capabilities",{})
            categories={"miles":("airline_miles",),"lounges":("airport_lounge","domestic_lounge","international_lounge","unlimited_global_lounge","unlimited_domestic_lounge","unlimited_international_lounge"),"forex":("zero_forex",),"hotel":("hotel_loyalty",),"international":("zero_forex","international_lounge","unlimited_global_lounge","unlimited_international_lounge"),"domestic":("domestic_lounge","unlimited_global_lounge","unlimited_domestic_lounge","travel_booking_discounts")}
            if any(k in caps for k in categories.get(priority,())):
                score+=60 if priority!="lounges" or any(k in caps for k in ("domestic_lounge","international_lounge","unlimited_global_lounge","unlimited_domestic_lounge","unlimited_international_lounge")) else 15
        if pref=="no_fee" and fee_free: score+=10
        checks=check_requirements(c,requirements)
        verified=all(x["status"]=="matched" for x in checks)
        available=c.get("availability","standard") in ("standard","invitation_only") and c.get("product_type")=="credit_card"
        # Do not pitch premium-fee products for a broad everyday/travel preference without
        # high-income context or explicit hard benefits/product/issuer requirements.
        premium_ok=not (c.get("fee") or 0)>=10000 or has_requirements or profile.get("income",0)>=200000
        # Secured alternatives are considered only if explicitly requested; avoid asking
        # ordinary customers to lock deposits solely due to a no-fee preference.
        secured_ok="secured_card" not in c.get("verified_capabilities",{}) or "secured_card" in requirements.get("must_have",[]) or requirements.get("product_id")==c["id"]
        allowed=available and premium_ok and secured_ok and e["status"]!="not_eligible" and (pref!="no_fee" or fee_free) and verified
        if c.get("availability")=="invitation_only": score-=0.25
        rows.append({"card":c,"eligibility":e,"fit_score":round(score,2),"shortlisted":allowed,
                     "requirement_checks":checks,"fit":c["tag"],"calculation":None})
    rows.sort(key=lambda r:(r["shortlisted"],r["fit_score"]),reverse=True)
    best=next((r for r in rows if r["shortlisted"] and (r["fit_score"]>0 or has_requirements)),None)
    if spend and len(spend)==len(CATEGORIES) and total==0: best=None
    status="recommended" if best else "no_verified_match" if has_requirements and not any(r["shortlisted"] for r in rows) else "no_match"
    # Unverified options are research directions, not offers; only after customer opts to explore.
    research=[]
    if status=="no_verified_match":
        for r in rows:
            if r["eligibility"]["status"]=="not_eligible" or r["card"].get("availability") not in ("standard","invitation_only"): continue
            if r["card"]["id"] not in research and not any(x["status"]=="conflict" for x in r["requirement_checks"]):
                research.append(r["card"]["id"])
            if len(research)==3: break
    note="Qualitative lifestyle-fit shortlist, not comprehensive ranking or approval. All explicit must-haves must be positively verified in the dated catalogue before recommending. Points and cash are not interchangeable. No-fee preference excludes uncertain or promotional fees."
    if status=="no_verified_match":
        note+=" No featured card is verified to satisfy all your requirements together. This is a catalogue coverage gap, not a claim about the entire market. Do not pitch a near-match as suitable. Offer a human-executive callback simulation for the uncovered requirement; only relax a requirement if the customer chooses."
    return {"status":status,"best_id":best["card"]["id"] if best else None,"cards":rows,"requirements":requirements,
            "unverified_research_ids":research,"note":note,"travel_focus":profile.get("travel_focus")}

def search_faq(query,card_id=None):
    if not isinstance(query,str) or not query.strip(): raise ValueError("Question required.")
    if card_id is not None and card_id not in CARDS: raise ValueError("Unknown card.")
    q=re.sub(r"[^a-z0-9 ]"," ",query.lower()); q=" ".join(q.split())
    tokens=set(q.split())
    detected=find_products(query)
    target=card_id or (detected[0]["id"] if len(detected)==1 else None)
    ranked=[]
    for f in CATALOGUE["faq"]:
        if f.get("card_id") and f["card_id"]!=target: continue
        score=0
        for k in f["keywords"]:
            kt=set(k.lower().split())
            if kt and kt <= tokens: score+=3+len(kt)*2
        if target and f.get("card_id")==target and score: score+=4
        if score: ranked.append((score,f))
    ranked.sort(key=lambda x:x[0],reverse=True)
    matches=[]
    for _,f in ranked[:4]:
        item={k:f[k] for k in ("id","question","answer","group")}
        if f.get("card_id"): item["official_url"]=CARDS[f["card_id"]]["official_url"]
        elif f.get("official_url"): item["official_url"]=f["official_url"]
        matches.append(item)
    return {"matches":matches,"as_of":CATALOGUE["as_of"],
            "note":"Only answer if a returned FAQ directly addresses the question. Otherwise clarify, use product lookup or say you cannot verify." if matches else "No matching FAQ; clarify the question, use product lookup or politely acknowledge uncertainty."}
def redact(text):
    # Defense in depth for visible transcripts. Audio is sent to the model before redaction.
    text=re.sub(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b","[redacted ID]",str(text),flags=re.I)
    text=re.sub(r"\b(OTP|CVV|CVC|PIN|passcode)\s*(?:is|:|=)?\s*\d{3,8}\b",r"\1 [redacted credential]",text,flags=re.I)
    text=re.sub(r"\b(password)\s*(?:is|:|=)\s*[^\s,;]+",r"\1 [redacted credential]",text,flags=re.I)
    text=re.sub(r"(?<!\w)(?:\d[ -]?){10,19}(?!\w)","[redacted number]",text)
    text=re.sub(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b","[redacted email]",text)
    return text
def find_products(query):
    """Longest exact token phrase match; never guess between product variants."""
    if not isinstance(query,str) or not query.strip(): return []
    norm=lambda x:" ".join(re.sub(r"[^a-z0-9 ]"," ",x.lower()).split())
    q=" "+norm(query)+" "
    hits=[]
    for c in CARDS.values():
        aliases=[c["name"],c["id"].replace("_"," "),*c.get("aliases",[])]
        score=max((len(norm(a)) for a in aliases if " "+norm(a)+" " in q),default=0)
        # Issuer fallback ONLY for an exact issuer query. Unknown named products must
        # never silently resolve to another card from the same bank.
        if not score and norm(query)==norm(c["bank"]): score=1
        if score: hits.append((score,c))
    maxscore=max((score for score,c in hits),default=0)
    return [c for score,c in hits if score==maxscore]

def product_summary(card):
    return {k:card[k] for k in ("id","bank","name","tag","fee_note","eligibility_note","availability","availability_note","product_type","verified_capabilities","reward_summary","official_url")}

QUESTION_TOPICS=("fees","rewards","benefits","eligibility","lounge","forex","availability","exceptions","application","other")
def product_answer(args, profile):
    """Direct structured facts for product questions; source as backup, not the spoken answer."""
    topic=args.get("topic","other")
    if topic not in QUESTION_TOPICS: raise ValueError("Select a recognized question topic.")
    cid=args.get("card_id")
    query=args.get("product_query","")
    if cid is not None and (not isinstance(cid,str) or cid not in CARDS): raise ValueError("Unknown card ID.")
    if not isinstance(query,str) or len(query)>160: raise ValueError("Select a product name only.")
    if cid and query:
        detected=find_products(query)
        if not detected or not any(c["id"]==cid for c in detected):
            return {"status":"unresolved","reason":"product_not_covered","note":"The requested product and catalogue ID do not agree. Clarify or offer a callback; do not substitute another card."}
    if cid: matches=[CARDS[cid]]
    else: matches=find_products(query)
    if not matches:
        if not cid and re.fullmatch(r"(?:citi|citibank|citi bank)(?: credit cards?)?",query.strip(),re.I):
            faq=next(f for f in CATALOGUE["faq"] if f["id"]=="citi_migration")
            return {"status":"answered","reason":None,"issuer_notice":faq["answer"],"official_url":faq["official_url"],"note":"Explain the migration directly, then clarify the legacy product. Existing account-specific terms may differ."}
        return {"status":"unresolved","reason":"product_not_covered","note":"I do not have this named product in the snapshot. Offer a human-executive callback; do not invent details."}
    if len(matches)>1:
        return {"status":"clarify","matches":[product_summary(c) for c in matches],"note":"Ask which variant the customer means."}
    c=matches[0]; e=eligibility(c,profile)
    detail=args.get("detail","general")
    if detail not in ("general","exact_income","exact_age","guest_access","waiver_threshold","individual_offer","credit_limit","exact_apr"):
        raise ValueError("Unknown fact detail.")
    facts={"card_id":c["id"],"name":c["name"],"topic":topic,"availability":c["availability"],"availability_note":c["availability_note"],
           "joining_fee_before_tax":c["joining_fee"],"annual_fee_before_tax":c["fee"],"published_waiver_threshold":c["waiver"],"fee_note":c["fee_note"],"reward_summary":c["reward_summary"],"features":c["features"],"caveats":c["caveats"],"eligibility":e,
           "published_age_rules":c.get("age_rules",{}),"published_income_rules":c.get("income_rules",{}),"verified_capabilities":c["verified_capabilities"],"sources":c["sources"],"as_of":CATALOGUE["as_of"]}
    unresolved=None
    if detail=="individual_offer" or detail=="credit_limit": unresolved="individual_fee_or_conflicting_terms" if topic=="fees" else "unverified_specific_detail"
    elif detail=="exact_income" and not c.get("income_rules"): unresolved="unverified_specific_detail"
    elif detail=="exact_age" and not c.get("age_rules"): unresolved="unverified_specific_detail"
    elif detail=="guest_access" and not any("guest" in t.lower() for t in c["features"]+c["caveats"]): unresolved="unverified_specific_detail"
    elif detail=="waiver_threshold" and c["waiver"] is None and (c["fee"] is None or c["fee"]>0): unresolved="unverified_specific_detail"
    elif detail=="exact_apr" and not any(re.search(r"(?i)(?:interest|finance charges|APR).{0,60}\d", t) for t in c["features"]+c["caveats"]): unresolved="unverified_specific_detail"
    elif topic=="fees" and (c["fee"] is None or c["joining_fee"] is None or c.get("fee_certainty")=="conditional"): unresolved="individual_fee_or_conflicting_terms"
    elif topic=="fees" and re.search(r"\bciti(?:bank)?\b",query,re.I): unresolved="individual_fee_or_conflicting_terms"
    elif topic=="application" and c["availability"]!="standard": unresolved="application_availability"
    elif topic=="lounge" and "airport_lounge" not in c["verified_capabilities"] and not any("lounge" in x.lower() for x in c["features"]+c["caveats"]): unresolved="unverified_specific_detail"
    elif topic=="forex" and "zero_forex" not in c["verified_capabilities"] and not any(any(k in x.lower() for k in ("forex","foreign currency","foreign-currency")) for x in c["features"]+c["caveats"]): unresolved="unverified_specific_detail"
    elif topic=="other": unresolved="unverified_specific_detail"
    return {"status":"partial" if unresolved else "answered","reason":unresolved,"facts":facts,
            "note":"Lead with the actual figures and conditions. Use the source link as supporting evidence, not instead of answering. If the exact requested detail remains unknown, flag it and offer a human-executive callback."}

HANDOFF_REASONS={
    "no_verified_match":"No featured card satisfies every confirmed requirement.",
    "product_not_covered":"Requested product is not in the catalogue.",
    "individual_fee_or_conflicting_terms":"A specific fee or offer cannot be confirmed.",
    "application_availability":"Application or invitation availability needs an executive.",
    "unverified_specific_detail":"A specific product detail needs further verification.",
    "unresolved_objection":"The customer's objection remains unresolved.",
    "tool_failure":"A card-related lookup or calculation could not be completed.",
    "customer_requested":"Customer requested a human executive.",
}
SLOTS=("weekday_morning","weekday_afternoon","weekday_evening","weekend")
def prepare_lead(args, profile, recommendation, handoff=None):
    kind=args.get("kind"); card_id=args.get("card_id")
    if kind not in ("callback","application"): raise ValueError("Invalid follow-up type.")
    if card_id is not None and (not isinstance(card_id,str) or card_id not in CARDS): raise ValueError("Choose a known product or leave it unspecified for a callback.")
    if kind=="application":
        if card_id not in CARDS: raise ValueError("Select a product before preparing an application.")
        c=CARDS[card_id]
        if c.get("availability")!="standard" or c.get("product_type")!="credit_card":
            raise ValueError("This product is not verified as open for new applications. Offer an eligibility callback instead.")
        if recommendation and recommendation.get("status")=="recommended" and not any(r.get("shortlisted") and r["card"]["id"]==card_id for r in recommendation.get("cards",[])):
            raise ValueError("Choose a matching card from the current verified shortlist.")
        if eligibility(c,profile)["status"]=="not_eligible": raise ValueError("Published criteria conflict with the supplied profile. Offer a general eligibility callback, not an application.")
        if any(x["status"]!="matched" for x in check_requirements(c,profile.get("requirements",{}))):
            raise ValueError("This card does not meet all verified must-haves. Offer a callback without a selected card.")
        if profile.get("preference")=="no_fee" and not (c["fee"]==0 and c["joining_fee"]==0 and c.get("fee_certainty")!="conditional"):
            raise ValueError("This card does not meet the confirmed no-fee preference.")
    name=clean_name(args.get("name") or args.get("alias") or profile.get("name") or "")
    slot=args.get("preferred_slot")
    if kind=="callback" and slot not in SLOTS: raise ValueError("Select a valid callback time window.")
    reason=handoff.get("reason") if handoff else "customer_requested"
    return {"kind":kind,"card_id":card_id or None,"card_name":CARDS[card_id]["name"] if card_id else "General card / eligibility query",
            "name":name,"alias":name,"preferred_slot":slot if kind=="callback" else None,"reason":reason,
            "reason_label":HANDOFF_REASONS.get(reason,HANDOFF_REASONS["customer_requested"]),"status":"awaiting_confirmation"}
def confirm_lead(pending,approved):
    from datetime import datetime,timezone
    if not isinstance(approved,bool): raise ValueError("Explicit confirmation required.")
    if not pending: raise ValueError("No pending request.")
    if approved:
        return {**pending,"status":"confirmed_simulation","consent":True,"confirmed_at":datetime.now(timezone.utc).isoformat()}
    return {"status":"declined","consent":False}
