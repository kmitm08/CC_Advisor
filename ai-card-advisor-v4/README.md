# Aster Card Advisor — V6.3

Aster is an independent interview prototype for real-time, multilingual credit-card sales and needs-based guidance. Mira connects to Gemini Live and uses deterministic Python tools and a curated catalogue of 33 product/reference records across 14 issuer/partner groups, 175 FAQs, calculator, and consent-based simulated applications/callbacks. Products are a dated official-source snapshot, not a live bank feed or real underwriting. No actual bank or executive is contacted.

## What's new in V6.3

- Fixes the Richa transcript: the expected profile field is captured at the start of each turn and unambiguous answers are recovered from the confirmed input transcript even when Gemini omits or misclassifies a tool call. No endless occupation loop. After two unresolved answers, type or explicitly skip.
- Restores a friendly, personalized acknowledgement and single next question. Grocery and dining priorities are recorded without inventing spending amounts and influence ranking.
- Pins Gemini Live's voice to Aoede (optional GEMINI_VOICE override). If the initial native audio fails the grounding check, the relay requests one verified re-render in the same configured voice; unverified audio remains blocked. A failed native render can use only an explicitly recognized female browser voice; otherwise the verified text is shown.
- 112 Python tests and 23 frontend tests passed locally, including Richa's exact utterances and a mock provider that gives no tools or an incorrect route. See MIRA_V6_3_QA.md for the final live gate.

## Previous V6.2 improvements

- Name-first discovery, then requirements, occupation, income and age (optional answers may be declined). The server selects the next missing question.
- Verified speech: only catalogue-backed recommendation and product/FAQ scripts are released for business turns. Mismatched model audio is discarded and the browser reads the verified script.
- Manual speech boundaries: a 1.52-second quiet period ends a customer turn. Mira waits for completion, speaks once, and offers explicit Finish speaking / Interrupt Mira controls.
- Consent-based application and callback review uses the customer's first name; the screen clearly discloses that requests are not sent to a real bank.
- Versioned frontend assets and rejection of stale voice clients. See MIRA_V6_2_QA.md for historical release tests.

## Catalogue expansion in V6

- Five verified unlimited domestic + international lounge products (HDFC Diners Black Metal, HDFC INFINIA Metal, Axis Magnus, ICICI Emeralde Private Metal, Times Black ICICI); SBI AURUM has unlimited overseas lounge access, with domestic visits capped. Invitation-only availability is displayed rather than promised as an open application; known income and age constraints are checked.
- RBL World Safari/Plus, YES BANK Niyo unsecured, SBM Niyo FD-backed, five Amex reference products, Axis Horizon, Axis REWARDS, Olympus migration reference, IndianOil Premium, HSBC TravelOne, HDFC Regalia Gold and SBI ELITE/AURUM. Citi's consumer products migrated to Axis; Amex India says new applications are temporarily paused. Paused, migration-only and charge-card references cannot enter the new-application shortlist.
- Direct answer tool for facts, fee and waiver amounts, age/income criteria, benefits, availability and exceptions. Links are supporting evidence, not the spoken answer.
- No-match and unresolved fact outcomes create an executive callback offer, without requiring a card. A routed FAQ or objection without grounded tool evidence at turn completion triggers a visible specialist offer. A disconnected voice session preserves pending fictional callback details for manual review. The model is instructed to flag unresolved objections. Customer consent is required; a UI form works even when voice is not connected. A simulation is never a real appointment.
- Voice via microphone or **Start without microphone** (typed input to the same Gemini Live native-audio session). Gemini output transcript and audio playback are used when supported. No extra AI model or paid service.

## Run locally

Python 3.10+ (tested pinned version in .python-version); in the project folder:
```sh
python -m venv .venv
# Windows PowerShell: .venv/Scripts/Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Set GEMINI_API_KEY and GEMINI_MODEL privately in your environment.
python app.py
```
Open http://localhost:8000 in Chrome or Edge. Key and exact model ID must match your successful AI Studio Live test; default is gemini-4-live and can be overridden by GEMINI_MODEL. Without key, all sample cards, manual FAQ, calculator and simulated follow-up flows work. Never put the key in the repo.

## Update the existing Render deployment

See DEPLOYMENT.md. Keep the existing Render root directory `ai-card-advisor-v4` if that is where you uploaded V4: upload the **contents** of this V6.3 project to that GitHub folder, replacing the same filenames, rather than nesting another project folder. Existing key/model/port settings are unchanged. Deploy latest commit and confirm the catalogue shows **33** records and **175** FAQs; /health must report 6.3. Include the new conversation.py.

## Knowledge base and files

- `catalogue.json` is the single editable structured knowledge base. Each record includes official source URLs, fees, rewards, conditions, age/income rules where verified, capability evidence, availability and aliases; unknown exact fees are null. No live scraping. Use SOURCE_CATALOGUE.md for provenance; refresh JSON and run tests before redeploying.
- `app.py`: aiohttp HTTP/WebSocket relay, Gemini Live setup, 12 function declarations and session state; no key in browser.
- `engine.py`: deterministic matching, product answer, FAQ retrieval, calculators and consent validation.
- `conversation.py`: deterministic discovery, verified spoken scripts, audio-match guard, fee and lounge constraint handling.
- `routing.py`: semantic intent routing and guardrails. Model declares intent; backend validates tools.
- `public/`: browser UI, audio worklet, catalogue/FAQ search, verified fact panel, evaluator and manual follow-up.
- `tests/`: Python tests and Node frontend harness, optional real browser and real provider smoke tests.
- `ARCHITECTURE.md`, `TEST_REPORT.md`, `SOURCE_CATALOGUE.md`, `DEPLOYMENT.md`: submission documentation.

## Acceptance scenarios

1. Start voice. Mira greets naturally; speak Hindi/Marathi or switch languages. Ask about travel, unlimited international and domestic lounges, fee budget and income. Expect a premium benefit-fit shortlist, not a catalogue gap. Invitation and published criteria must be explicit.
2. Ask about the Diners Black joining/renewal fee (₹10,000 before tax, ₹8 lakh eligible renewal waiver), eligibility, points and lounge coverage. Expect the verified answer rather than an instruction to go read the bank's page.
3. Ask about an unknown card, contradictory ShopRite fees, or request lifetime-free + unlimited global lounges + hotel loyalty. Explain known facts and offer callback. Confirm with first name Sam and weekend, then see the simulation in the evaluator. Decline should never create a lead.
4. Ask for a SBI Cashback application simulation using a first name. Review and confirm; no personal/financial identifiers requested.
5. Ask for a new Citi Prestige or Amex Platinum Travel; Citi migration and Amex pause should be explained; no new application for either.
6. Test sample profiles with key absent: digital shopper, traveller, fee-conscious, premium (verified fit), complex requirements (callback). Test both manual application and callback with acknowledgement. No provider quota used.
7. Ask about today's weather; agent cannot access real-time weather. Small talk is allowed. Opt out; no further sales/lead capture unless customer explicitly resumes.

## QA commands

```sh
python -m unittest discover -s tests -v
node --test tests/frontend.test.cjs
```
Optional actual provider: `python tests/live_provider_smoke.py` (uses your private key/quota). Optional real Chromium: `python tests/browser_smoke_manual.py` with app running; needs Playwright and browser binary. See the current limitations in MIRA_V6_3_QA.md; older reports are historical. Free hosting may sleep, and provider quota/model availability can change. Keep billing disabled if zero spend is essential.
