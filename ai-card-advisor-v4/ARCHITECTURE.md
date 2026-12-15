# Aster Card Advisor — architecture note — V4

## Objective
A real-time AI sales and guidance assistant that can discover needs, pitch a relevant real credit card, handle objections and questions, and prepare a consent-based simulated application/callback. Aster is independent of the issuers.

    Browser (microphone / playback / text / transcript)
                     ↕ WebSocket: audio + events
    Python aiohttp relay  ↔  Gemini Live native audio model
                ↓ function calls and validated results
        Deterministic Python tools
        ├── Intent policy / sales opt-out / allowed actions
        ├── Confirmed must-have requirement gate
        ├── JSON card catalogue + FAQ → official issuer links
        ├── Qualitative card fit / verified must-haves / eligibility limits
        ├── Card-specific rewards estimates
        └── Pending fictional request → UI consent → confirmed simulation

## Model choice
One configurable Gemini Live native audio model (default deployment config gemini-4-live; use exact model ID available in user's successful Live test). It receives streaming microphone PCM and generates streaming audio, transcriptions, dialogue and typed function calls. Native streaming avoids stitching independent STT, text LLM and TTS services, simplifies deployment and permits interruption. Multilingual ability depends on model; prompt requests natural switching and clarification if unclear. No second paid model. Key is server-side.

The model is not the authority for pricing or eligibility. Deterministic backend:
- route_intent: same Gemini model declares a bounded intent label; Python selects policy, tracks off-topic turns, blocks inappropriate sales operations, persists opt-out and logs the label
- set_requirements: validates complete confirmed must-have set; unknown or unsupported is not a match, no relaxation without customer agreement
- update_profile: customer-confirmed fictional information and partial updates
- recommend_cards: qualitative heuristic, no made-up eligibility or cash comparison
- lookup_card: named product details with official links and dates
- verify_product: local snapshot check, caveats and source links; no live claim
- search_faq: keyword/phrase match across 70 questions, including product-specific entries
- calculate_rewards: five card-specific calculators using confirmed eligible spend and caps; otherwise missing data or unsupported
- prepare_followup: create pending fictional request, independent UI confirmation required

No embedding database needed at this scale. JSON is editable and auditable. Real products, dated official-source snapshot checked 15 December 2026; no live bank scraping or APIs. Issuer determines approval and individual terms. Conflicts disclosed and official source linked.

## Experience and boundaries
Meaningful proactive greeting, natural small talk, language switching, interruption, no-pressure comparison, polite recovery from unclear speech or missing answers. Source links permit issuer verification. Manual calculator uses same backend without AI. Transcript and executed-tool log let assessors inspect what happened, not private model reasoning.

No real identity/financial data required; audio goes to Gemini. Never ask for OTP, CVV, PAN, Aadhaar or account number. Session state in memory; export contains fictional profile and tool outputs, not raw audio/transcript. No assumption about provider retention. Public demo uses server-side key, acknowledgement, per-process session/time limits, origin check, no bank integration.

## Deployment
GitHub repo → Render Python web service → HTTPS frontend/WebSocket relay → Gemini API. Configure key and tested Live model through environment variables. Free tier subject to quotas/sleep; public audio and language behavior must be tested after deployment with actual key. No public link or repository claimed from local package.

## Intent and requirement handling (V3)
Gemini Live semantically classifies customer intent using a structured function call rather than invoking a second model. The deterministic policy returns guidance, tracks consecutive off-topic calls, suggests a non-repetitive redirect after three, and pauses sales when the customer opts out. Live weather/current news are not available. No sales tools are allowed during unrelated chat, unsafe account issues, unclear speech or a paused sales state. Resume only if the model reports an explicit new card request. Function-call compliance and classification accuracy must be measured in live testing; this is not an independently verified intent detector.

Non-negotiable requirements are represented separately from preferences, with explicit issuer/card and fee constraints and a controlled list of benefit types. An unmapped hard constraint is marked other, deliberately blocking a recommendation until resolved. Positive capability evidence comes from the already curated product snapshot; missing evidence is unverified, not assumed false or true. The no_verified_match state is a coverage gap, not a market-wide absence. The backend also blocks simulated follow-up for a card that fails known hard requirements. Conditional benefits/individual approval still require issuer confirmation.

## V4 deployment QA
The Python backend uses Python 3.12.16/aiohttp 3.14.5 (pinned). All 55 Python and 11 Node VM/PCM tests passed; real provider/browser acceptance remains pending. No additional model or paid service. User can run optional live_provider_smoke.py privately with their own free-tier key. See TEST_REPORT.md.
