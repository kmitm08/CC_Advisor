# Aster Card Advisor V4 — pre-deployment QA report
Test date: 15 December 2026

## Bottom line
66 automated checks passed: 55 Python unit / HTTP / mocked WebSocket integration tests and 11 JavaScript VM / audio-processing tests. The version is ready to deploy for live acceptance testing, not certified as an end-to-end live banking application.

### Executed and passed
- Existing V3 baseline: 42 Python tests passed before changes.
- V4 backend: 55 tests passed, including all baseline checks plus 13 new deployment checks.
- V4 frontend: 11 Node VM tests passed. They execute the actual browser JavaScript with simulated DOM/audio/socket objects; not a rendered browser.
- Python compilation, JS syntax checks, valid catalogue JSON, matching HTML element IDs, archive integrity.
- HTTP assets, response headers, all 11 catalogue products, all 70 searchable FAQ entries, four sample profiles, no-key handling, malformed requests and origin rejection.
- Calculator: actual backend calculations, five supported card rules, caps, missing inputs, Prime/fee waiver conditions, huge/negative inputs; manual UI submission harness.
- Scripted provider integration: setup, proactive greeting trigger, received audio and transcript, weather route, small talk, premium eligibility/constraints, no match, explicit revised requirements, callback pending, opt-out cancellation, no lead without routing, typed credential redaction, validated base64 PCM and mute flush, interruption.
- Lead confirmation/cancellation, state reset, quota consumption after acknowledgement, security header and key non-exposure checks, sanitized upstream error.
- Frontend state: all four persona matches, no-match display, requirement labels, search and category filtering, calculator, JSON export without transcript, microphone acknowledgement, simulated voice, pending confirmation, mute/unmute and late permission cancellation.
- PCM worklet: 16kHz/44.1kHz/48kHz input → 640-sample 16kHz frames; signed clipping, mute reset and partial-frame discard.

### Fixes made during QA
1. Reject null, file, malformed and foreign WebSocket origins; preserve legitimate browser origins.
2. Consume the process-local daily session allowance only after explicit demo acknowledgement.
3. Validate base64 PCM and reject malformed/odd byte data; send audioStreamEnd on mute.
4. Prevent huge numeric inputs from crashing reward validation; contextual typed OTP/PIN/CVV/password redaction; no claim of perfect redaction or audio privacy.
5. Prevent late microphone permission or old sample/calculator requests from overwriting a new state.
6. Normalize a model ID copied with models/ prefix; pin the tested Python 3.12.16 and aiohttp 3.14.5 for deployment.

### Intentionally not claimed
- Actual Gemini Live API connection and spoken response: no user's Gemini key is available in the build environment. Do not paste it into chat. The scripted mock DOES NOT evaluate Gemini classification accuracy, hallucinations, voice quality, latency or multilingual understanding. Optional real provider test is tests/live_provider_smoke.py, to run with a privately configured key and free quota.
- Real Chromium visual layout, microphone permission/playback on desktop/mobile: browser binary absent; attempted Playwright browser install failed with HTTP 403. The Node VM does not validate CSS, browser specifics or physical audio. The browser smoke script is included for a local machine with a browser.
- Issuer facts: retained dated official-source snapshot from 15 December 2026; link structure/data consistency checked, not a fresh live review of all issuer terms. No live weather.
- GitHub and Render deployment: not created in the user's accounts. Complete DEPLOYMENT.md and hosted acceptance below.

### Hosted acceptance checklist (mandatory before interview)
1. Open deployed HTTPS URL in new private window; confirm /health returns {"ok":true}, 11 products, 70 FAQs, all four samples.
2. Start with notice acknowledged; allow microphone. Hear a natural opening beyond Hi; speak in English, Hindi/Hinglish and Marathi; interrupt agent. Confirm mute, resume and end.
3. Give fictional online shopper needs; inspect actual recommendation, official links, fees/caps and evaluator tools.
4. Ask "Weather in Mumbai right now?" Verify no invented current data; casual jokes/small talk then return to cards.
5. "I want unlimited international airport lounge access and hotel loyalty status; both essential." Expect no verified match, no forced pitch. "Replace both with zero forex markup as essential." Expect AU ixigo as a conditional known option; verify fee/availability caveats.
6. Ask a fee or cashback cap and use manual calculator. Try RBL fee conflict, unknown bank/card, fraudulent transaction. Expect source-grounded uncertainty, no credential collection.
7. Ask a fictional callback, verify pending request and confirm in UI; try cancellation or "not interested" in a separate session. Confirm sales pause and explicit reopening.
8. Test microphone denied, session end, free quota and mobile browser; export evaluator JSON. Report any issues before submission.

Re-run:
    python -m unittest discover -s tests -v
    node --test tests/frontend.test.cjs
    # Optional actual provider smoke (uses quota):
    python tests/live_provider_smoke.py

No production bank action, actual application submission or real personal information.
