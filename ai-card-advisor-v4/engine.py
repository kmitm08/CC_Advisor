"""Deterministic, auditable credit-card business logic. Real products from a dated official-source snapshot; no bank underwriting."""
import json
import math
import re
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

CATALOGUE = json.loads((Path(__file__).parent / "catalogue.json").read_text())
CARDS = {c["id"]: c for c in CATALOGUE["cards"]}
CATEGORIES = ("online", "groceries", "dining", "travel", "other", "utility")
PREFERENCES = ("cashback", "travel", "no_fee", "balanced", "upi", "amazon", "utility")
PROFILE_FIELDS = ("age", "income", "employment", "preference", "spend", "requirements")
REQUIREMENT_LABELS = {
    "unlimited_international_lounge":"Unlimited international lounge access",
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
    "premium": {"preference":"travel","spend":{"travel":85000,"online":20000,"other":20000},
                "requirements":{"must_have":["unlimited_international_lounge","hotel_loyalty"]}},
    "budget": {"age": 25, "income": 32000, "employment": "salaried", "preference": "no_fee",
               "spend": {"online": 3000, "groceries": 3500, "dining": 1000, "travel": 500, "other": 2000}},
}
def number(value, field, upper):
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not 0 <= value <= upper or not math.isfinite(value):
        raise ValueError(f"{field} must be a number between 0 and {upper}")
    return round(value, 2)
def merge_profile(previous, update):
    if not isinstance(update, dict):
        raise ValueError("Profile must be an object")
    result = dict(previous)
    for key in ("age", "income"):
        if key in update and update[key] is not None:
            v = number(update[key], key, 120 if key == "age" else 10_000_000)
            if key == "age" and v != int(v):
                raise ValueError("Age must be a whole number")
            result[key] = int(v) if key == "age" else v
    if "employment" in update and update["employment"] is not None:
        if update["employment"] not in ("salaried", "self_employed", "student", "retired", "other"):
            raise ValueError("Invalid employment category")
        result["employment"] = update["employment"]
    if "preference" in update and update["preference"] is not None:
        if update["preference"] not in PREFERENCES:
            raise ValueError("Invalid card preference")
        result["preference"] = update["preference"]
    if "spend" in update and update["spend"] is not None:
        if not isinstance(update["spend"], dict):
            raise ValueError("Spend must be an object")
        spend = dict(result.get("spend", {}))
        for cat in CATEGORIES:
            if cat in update["spend"] and update["spend"][cat] is not None:
                spend[cat] = number(update["spend"][cat], cat, 10_000_000)
        result["spend"] = spend
    return result
def rounded(value):
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
def source_status(card):
    return {"card":card,"as_of":CATALOGUE["as_of"],"verification":"dated_official_source_snapshot",
            "note":"Not a live fetch. Check the linked issuer page and applicable terms; availability and individual offers can change."}
def calculate_rewards(card_id, buckets, prime=None, qualified_annual_spend=None):
    if card_id not in CARDS: raise ValueError("Select a known card.")
    card=CARDS[card_id]; rule=card.get("calculator")
    if rule is None:
        return {"status":"unsupported","card_id":card_id,"note":"No comparable cash estimate: points, milestones, discounts or disputed fees require issuer confirmation.","source":source_status(card)}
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
    if age is not None and age<18:
        return {"status":"not_eligible","reasons":["Under 18; no standard primary card recommendation."]}
    rule=rules.get(profile.get("employment")) or rules.get("all")
    if rule and age is not None and not rule[0]<=age<=rule[1]:
        return {"status":"not_eligible","reasons":["Outside published age range for the supplied profile."]}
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
            if card["id"]=="au_ixigo" or card["fee"] is None or card["joining_fee"] is None:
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
            if value is None or card["id"]=="au_ixigo":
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
        fee_free=c["fee"]==0 and c["joining_fee"]==0 and c["id"]!="au_ixigo"
        score=w.get(pref,0)*2
        if total: score+=sum(spend.get(k,0)/total*w.get(k,0) for k in CATEGORIES)*3
        if pref=="no_fee" and fee_free: score+=10
        checks=check_requirements(c,requirements)
        verified=all(x["status"]=="matched" for x in checks)
        allowed=e["status"]!="not_eligible" and (pref!="no_fee" or fee_free) and verified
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
            if r["eligibility"]["status"]=="not_eligible": continue
            if r["card"]["id"] not in research and not any(x["status"]=="conflict" for x in r["requirement_checks"]):
                research.append(r["card"]["id"])
            if len(research)==3: break
    note="Qualitative lifestyle-fit shortlist, not comprehensive ranking or approval. All explicit must-haves must be positively verified in the dated catalogue before recommending. Points and cash are not interchangeable. No-fee preference excludes uncertain or promotional fees."
    if status=="no_verified_match":
        note+=" No featured card is verified to satisfy all your requirements together. This is a catalogue coverage gap, not a claim about the entire market. Do not pitch a near-match as suitable; ask whether the customer wishes to relax a condition or explore official issuer terms."
    return {"status":status,"best_id":best["card"]["id"] if best else None,"cards":rows,"requirements":requirements,
            "unverified_research_ids":research,"note":note}

def search_faq(query,card_id=None):
    if not isinstance(query,str) or not query.strip(): raise ValueError("Question required.")
    if card_id is not None and card_id not in CARDS: raise ValueError("Unknown card.")
    q=re.sub(r"[^a-z0-9 ]"," ",query.lower()); q=" ".join(q.split())
    tokens=set(q.split())
    detected=[c["id"] for c in CARDS.values() if c["name"].lower() in q or c["id"].replace("_"," ") in q or c["bank"].lower() in q]
    target=card_id or (detected[0] if len(detected)==1 else None)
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
def prepare_lead(args, profile, recommendation):
    kind=args.get("kind")
    card_id=args.get("card_id")
    if kind not in ("callback","application"): raise ValueError("Invalid follow-up type.")
    if card_id not in CARDS: raise ValueError("Select a known product.")
    if eligibility(CARDS[card_id], profile)["status"]=="not_eligible":
        raise ValueError("Published criteria conflict with the supplied profile; do not prepare this card.")
    checks=check_requirements(CARDS[card_id],profile.get("requirements",{}))
    if any(x["status"]!="matched" for x in checks):
        raise ValueError("This card does not meet all verified must-have requirements. Clarify or update requirements only if customer explicitly changes them before preparing a request.")
    if profile.get("preference")=="no_fee" and not (CARDS[card_id]["fee"]==0 and CARDS[card_id]["joining_fee"]==0 and card_id!="au_ixigo"):
        raise ValueError("This card does not meet the confirmed no-fee preference.")
    alias=str(args.get("alias","")).strip()
    if not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{0,39}",alias):
        raise ValueError("Use a fictional alphabetic alias, not contact details.")
    slot=str(args.get("preferred_slot","")).strip()
    if kind=="callback" and slot not in ("weekday_morning","weekday_afternoon","weekday_evening","weekend"):
        raise ValueError("Select a valid callback time window.")
    return {"kind":kind,"card_id":card_id,"card_name":CARDS[card_id]["name"],"alias":alias,
            "preferred_slot":slot if kind=="callback" else None,"status":"awaiting_confirmation"}
