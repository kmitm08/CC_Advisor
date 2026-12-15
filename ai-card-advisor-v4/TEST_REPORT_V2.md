# V2 quality test report

## Executed in build environment
- 30 automated tests passed using python -m unittest discover -s tests -v.
- Python modules compile and JavaScript syntax check passed (node --check public/app.js).
- HTTP routes return 11 products, 70 FAQs, sample profile recommendation, valid/invalid calculator cases and missing API key notice.
- Mocked Gemini WebSocket checks setup, initial greeting trigger, transcript/audio relay, tool calls, explicit confirmation and interruption. Transport simulation, not actual Gemini spoken output.
- Reward tests: SBI separate online/offline caps; HDFC separate CashPoints caps; Axis shared accelerated cap; HSBC snapshot cap; Amazon Prime conditions; no inferred waiver; invalid/incomplete inputs; unsupported point products.
- Matching: sample personas, partial profile, no-fee preference, underage exclusion, unknown eligibility, published age-rule exceptions and zero spend.
- FAQ: relevant match, no-match fallback, fraud, card-specific lookup, source conflict.
- Consent: pending, confirmation, refusal, profile changes, invalid alias, contact number rejection, session limits.

## Hosted manual acceptance (not yet verified)
- Actual provider connection with user's exact model/key, microphone, audio output, first-turn greeting, barge-in and latency.
- English, Hindi, Hinglish, Marathi and other supported languages, switching and small talk.
- Objections, low income, unrelated topic, obscure card, uncertain fee, unknown language, fraud, no-interest refusal.
- UI: 11 cards/source links, FAQ search/filter, calculator, mobile layout, agent updates, evaluator export and consent.
- Microphone denied, quota, disconnection, no key leakage, no real information and cancellation.
- Validate bank terms at application time; snapshot is not live verification.

Actual end-to-end audio/browser and behavior still require real provider and browser testing. Build environment lacks runnable Chromium binary. Browser smoke script provided for local testing. Prompt compliance not guaranteed by mocked tests.
