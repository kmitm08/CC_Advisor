# Mira V6.4 — consolidated quality assurance and release gate

## Why this release
V6.3 fixed unambiguous profile capture but the deployed travel transcript showed a repeated "Sorry" loop after discovery, even though the words were transcribed correctly. Missing model route calls were wrongly treated as hearing failures. A speech rendering command was also injected into the same conversational session, creating risk of disrupting the dialogue. The browser fallback could change the perceived voice.

## Changes
- Keep 33 actual verified catalogue records, 175 FAQs and deterministic business validation; do not roll back to an older weaker catalogue.
- Restore native ordinary conversation and harmless next-question variations. Use a backend intent fallback for explicit recommendation, FAQ, objection, callback and profile requests; don't penalize missing routing calls. A bare valid request is not an unrecognized utterance.
- When the initial native audio does not verify, render the verified script via a separate speech-only Gemini connection with the same configured voice; never send rendering instructions into the main conversation. No browser speech synthesis. If native rendering is unavailable, show the verified text instead of switching voice.
- Empty/phantom input turns have no spoken reply and restore pre-turn state. Approximate age "early 30s" is captured as 30–33, not invented exact age. Clarify which travel benefit matters most before generic travel recommendations, unless the customer prefers to proceed directly.
- Preserve fee-constraint re-ranking, verified facts, FAQ retrieval, application/callback consent review, and opt-out.

## Local regression results
117 Python backend tests and 23 frontend logic tests passed (140 total). The V6.4 conversation replay uses the actual relay with a deliberately faulty scripted provider that transcribes Richa's full travel conversation but omits routing/profile calls and incorrectly responds "Sorry, could you repeat that?" every turn. The backend recovers the profile, records the age range, asks the focused travel question, answers repeated recommendation requests, answers both job/purpose questions, suppresses a phantom microphone turn, answers a fee question, offers callback for an unknown exact credit limit and captures a weekend callback. Tests verify that render commands never enter the dialogue connection, every accepted audio chunk has the matching native reply, and both connections are configured for the same voice. Earlier automated adversarial tests cover unsupported cards, cashback fee objection, application validation, minimum-dues FAQ, opt-out and microphone turn control. Frontend tests verify that no browser default or alternate voice starts when a verified text fallback is received.

## Deployed acceptance checklist (must run on actual browser after upgrade)
1. /health = 6.4; hard refresh. Start voice. Say Richa, travel rewards, self-employed travel blogger, ₹1.4 lakh monthly, early 30s. Mira should ask a focused travel-priority question rather than make an immediate generic pitch.
2. Ask "Can you recommend me a suitable card for my requirements?" twice, then "What is your job?" and "Why are we discussing credit cards here?" Expect appropriate responses, no repeat loop, no unsolicited apology, no voice switching.
3. Say you want airline miles or unlimited lounges; ensure a relevant catalogue-backed answer, clarify lounge geography where needed. Ask about published fees, rewards and eligibility. Raise an annual fee objection; no unsupported card names.
4. Accept a verified card application, review the correct card and first name, confirm only on screen. Unknown exact credit limit should lead to a callback offer, preferred slot and explicit review/confirmation. Decline and opt-out respected.
5. Ask a general FAQ about minimum amount due or credit scores. Test a short pause and explicit Interrupt Mira; check audio quality and realistic response time.

## Limitations and honest status
No private Gemini API key is available locally. The tests use scripted upstream messages and a browser-logic test harness, not actual Gemini or the submitted microphone. V6.4 has not yet been deployed or certified live. Native voice fidelity and latency require the user's hosted test. Isolated native rendering may add time or consume free-tier quota, and a rejected rendering is displayed as text. Model transcription and multilingual quality remain provider dependent. The product facts are a snapshot, not live lending decisions; simulated requests are stored for review and not sent to real banks/executives.
