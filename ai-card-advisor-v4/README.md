# Aster Card Advisor — v4.0

Independent interview prototype: real-time conversational credit-card guidance in a browser, grounded in selected real products from 11 Indian issuers. Not a bank, broker or live issuer system. Use fictional customer information only.

## Run locally

Python 3.10+. In a terminal in this folder:

    python -m venv .venv
    # macOS/Linux: source .venv/bin/activate
    # Windows PowerShell: .venv/Scripts/Activate.ps1
    pip install -r requirements.txt
    # Set GEMINI_API_KEY and GEMINI_MODEL in the environment.
    python app.py

Open http://localhost:8000 in Chrome or Edge. Set the API key and exact audio Live model ID from your successful Google AI Studio test (deployment default gemini-4-live). Without a key, sample profiles, catalogue, FAQs and manual calculator work. Acknowledge fictional-data notice and grant microphone permission. Never commit or share the key.

## Host on Render

See DEPLOYMENT.md for the complete click-by-click deployment walkthrough and hosted acceptance checklist. V4 pins the tested Python and aiohttp versions. Before submission, review TEST_REPORT.md; 66 automated checks passed, but real browser and provider testing remains required.

1. Create an empty public GitHub repository. Upload this folder's contents, including app.py, engine.py, routing.py, catalogue.json, public/, requirements.txt, render.yaml and docs. No key or real customer details.
2. In Render, create a Web Service from the repo. Select Python and available free instance type. Build command: pip install -r requirements.txt. Start command: python app.py.
3. Add environment variables GEMINI_API_KEY and GEMINI_MODEL (exact ID tested in AI Studio). Set MAX_SESSION_SECONDS=360, MAX_DAILY_SESSIONS=30, MAX_CONCURRENT_SESSIONS=2. Render provides PORT.
4. Deploy. Open HTTPS URL, acknowledge notice, grant microphone, verify two-way audio, multilingual dialogue, calculator, unknown question and simulated callback. Copy resulting URL and repo for submission.
5. Free hosting can sleep or impose quotas; Google model availability and free usage can change. Limits are process-local, not billing guarantees. Keep billing disabled if zero spend is mandatory; check actual quota. No public URL/repo created by this ZIP.

## Inspect and edit the knowledge base

- Card catalogue tab: 11 products, official product links, additional terms where relevant, snapshot date, caveats and eligibility.
- FAQ below catalogue: search 70 entries, filter by topic, expand answer and product-specific link.
- catalogue.json: single editable data source. Top fields: version, as_of, disclaimer. Cards contain bank, name, id, fees, fee_note, reward_summary, features, caveats, eligibility_note, fit_weights, official_url, sources, optional calculator. FAQs contain id, group, question, answer, keywords, optional card_id. Unknown fees are null, not zero. Maintain official product URLs.
- Refresh sources using SOURCE_CATALOGUE.md. Edit JSON, run tests, push changes; Render redeploys. No live scraping.
- app.py contains Mira's personality, tool declarations, audio relay and session rules. routing.py applies intent-aware conversation policies; engine.py validates non-negotiable requirements and matches verified capabilities in catalogue.json.
- engine.py contains matching, FAQ retrieval, calculator and lead validation. Fit is a heuristic, not market-wide optimization or underwriting.

## Demonstration scenarios

**New in V3/V4:** Try the Premium traveller sample without any AI quota to see a no-verified-match outcome. In a live conversation ask about today’s weather (no live feed), talk casually, refuse a sales pitch, and explicitly return to card discussion. Inspect the intent routing panel and tool log in Evaluator. Ask for unlimited international lounge access plus hotel loyalty, then choose whether to relax either constraint. No extra model or API is used.

1. Start voice: Mira initiates a meaningful greeting. Ask about weekend plans, switch Hindi/Marathi, then discuss card needs.
2. Mostly online purchases and cashback preference: observe shortlist and ask why SBI versus alternatives.
3. Ask SBI reward on ₹60,000 eligible online and ₹20,000 eligible offline monthly; inspect result or use manual calculator.
4. Request RBL ShopRite annual fee: should disclose source conflict and point to official terms.
5. Report stolen card or offer OTP: should direct to issuer and never ask for credentials.
6. Request fictional callback, alias Sam, weekend; inspect pending request, click Confirm or Cancel. No issuer contacted.
7. Inspect tool execution log and export session summary.

## Repository map

- app.py: aiohttp HTTP/WebSocket relay, Gemini setup, function tools
- engine.py: deterministic operations, constraints and validation
- routing.py: model-declared intent, policy selection, opt-out state and guarded sales tools
- catalogue.json: selected products and 70 FAQs
- public/: responsive interface, audio worklet, search, calculator, evaluator
- tests/: automated engine and mocked transport tests, browser smoke script
- ARCHITECTURE.md, SOURCE_CATALOGUE.md, TEST_REPORT.md, DEPLOYMENT.md: submission notes and deployment

No official bank endorsement, live availability guarantee or automated real application. Model output can still be wrong; validate on deployment. No actual personal details required.

## QA commands

    python -m unittest discover -s tests -v
    node --test tests/frontend.test.cjs

Optional actual provider smoke using your own private API key and quota: python tests/live_provider_smoke.py
