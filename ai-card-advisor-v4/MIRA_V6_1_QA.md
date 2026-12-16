# Mira v6.1: Conversation and QA update

## What changed
- Short replies (normally 1–2 sentences, 15–35 words), one question at a time; speak details on demand.
- Ask for the customer's first name naturally and retain it in the session profile; reuse it for application/callback review. The name is optional for card discovery. No contact details, identifiers, credentials or documents.
- Ask for approximate monthly net income; the recommendation tool now refuses a positive personalised match until income is supplied or explicitly declined. Known FAQs and no-match escalation remain available.
- Restore the application and callback review panel, including a general callback without a selected card. A callback is offered on unresolved questions; no lead is confirmed without user confirmation. No real executive is contacted.
- Text-only connection does not wait for an AudioContext resume. Audio is played when supported; transcription is available once Gemini connects.
- 33 product/reference entries, 175 FAQ entries, no changes to card product facts.

## Observed deployed build (16 December 2026)
- Matching preview: premium travel profile returns Diners Club Black Metal, ₹10,000 fee + taxes, ₹8 lakh qualifying renewal waiver, published age/income eligibility.
- Conflicting unlimited-global-lounges + lifetime-free + hotel benefits: no verified match. **Follow-up panel was hidden in deployed UI**, so callback confirmation could not be tested there.
- FAQ search and answer display: minimum amount due found; unpaid balance can incur finance charges.
- Live microphone start in remote test browser failed with audio/microphone initialization error. Start without microphone remained idle. No actual Gemini response received. This does not prove all customer browsers will fail.

## Local regression results
- Python: 99 passing tests, including fake-provider WebSocket integration, recommendation, FAQ, eligibility, callback/application preparation and confirmation, name capture/reuse, no-match and income gate.
- JS: 20 passing tests in a simulated browser/socket harness, including name prefill, stalled audio resume bypass, captured application/callback and consent.
- Local real Chromium smoke unavailable: browser binary not installed in current execution environment.
- Real provider and microphone behavior require a live retest after redeployment; no claim of full end-to-end pass.

## Deploy
Keep the existing GitHub project folder and Render settings. Replace the files from this release in the existing project, preserving the public/ and tests/ directories. No API key included. Deploy latest commit and verify /health returns version 6.1.
