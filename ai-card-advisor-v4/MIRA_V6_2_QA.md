# Mira V6.2 — release gate
16 December 2026

## Why this release exists
The customer's live transcript showed repeated questions, a misnamed HDFC card, an out-of-catalogue IDFC recommendation, and a later reversal. It also asked for clarification of the initial discovery sequence and excessive speech. The prior deployed site returned a verified Amazon Pay ICICI no-fee sample; however, the live typed-session button remained idle during our browser check, and the page appeared to have older frontend assets. The exact cause is unconfirmed. This document records local automated tests of V6.2, not certification of the deployed voice service.

## Local regression results
- Python: 107 tests passed.
- Node browser-logic harness: 22 tests passed.
- Catalogue: 33 records and 175 FAQs, unchanged product coverage.
- Adversarial fake-provider WebSocket tests intentionally output incorrect HDFC/IDFC recommendations and unsolicited follow-up speech. Only verified script/audio is released; the wrong product cannot be prepared as an application.
- Local endpointing logic: minimum voiced start; 38 consecutive 40-ms quiet frames (1.52 seconds) end the turn. No microphone input is streamed during Mira's reply. Finish speaking and Interrupt Mira provide explicit user controls.

| Assignment requirement | Local check |
|---|---|
| Pitch for profile and needs | Name, need, occupation, income, age; cashback recommendation; fee objection re-ranks using zero annual fee; unlimited lounge scope clarification |
| Fees, features, rewards, eligibility | Direct product-answer script, published rules and qualifications; unknown exact details route to specialist, not fabricated facts |
| Objection handling | Fee refusal handled with correct revised recommendation; unresolved objection/FAQ offers callback; opt-out respected |
| Interest and detail capture | Application references actual selected verified card; name and review/confirmation; callback accepts name and broad time slot |
| FAQ knowledge base | Retrieves relevant answers from 175-entry KB and speaks verified answer; unresolved answer offers specialist review |

## Live release gate — after deploying
1. Open /health; version must be 6.2. Hard-refresh the app. Catalogue must show 33 records and 175 FAQ entries.
2. Start voice, and say: Inky, cashback, salaried, 1.3 lakh monthly after tax, 32. Mira must ask only for missing details in that order, not repeat already answered questions. Expect a verified CASHBACK SBI Card recommendation.
3. Say "I don't want to pay every year some fee for the card." Expect a catalogue-backed Amazon Pay ICICI Card recommendation, no joining/annual fee, and cashback conditions. Neither HDFC Cashback Card nor IDFC FIRST Millennia is a recommendation.
4. Accept the application, verify the first name and selected card shown, then confirm the demo request. Declining/cancelling must not record a confirmation.
5. Ask about fees, rewards or minimum dues. Verify the spoken answer against the on-screen facts. Ask for a guaranteed exact credit limit; Mira must not invent it, and should offer a human callback. Accept and give a preferred slot, review, confirm. Opt out in a separate test; no further selling or data capture.
6. Test "unlimited lounge access": clarify domestic, international or both, then confirm the profile meets known eligibility. If no match, offer specialist assistance.
7. Speak with a short hesitation (<1.52s). Mira should not interrupt. After a longer silence she should respond once. Try Finish speaking and Interrupt Mira. Check both microphone and Start without microphone.
8. Test Hindi/Marathi discovery and check audio quality, exact factual answers, and latency on your actual browser/provider.

## Remaining limitations
A scripted upstream provider and JS harness do not prove actual Gemini connectivity, speech recognition quality, microphone sensitivity, or hosted latency. Native audio is buffered through turn completion; a short silence is intentionally allowed before generation. Automatic barge-in is replaced by an explicit interrupt. Browser speech may use a different voice; verified product/FAQ fallback is in English when native audio cannot be safely matched, and may be text-only if speech synthesis is unavailable. Selected catalogue is a dated snapshot, not live issuer underwriting. Application and callback requests are local simulations with on-screen disclosures and no real bank or human executive contacted. A caller who opts out cannot be forced into a callback.
