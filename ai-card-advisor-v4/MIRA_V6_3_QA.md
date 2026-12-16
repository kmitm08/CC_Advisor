# Mira V6.3 urgent corrective release — 16 December 2026

## Regression found in deployed V6.2
The user provided a live transcript in which Mira correctly transcribed "I'm a salaried person" several times but did not advance. The original backend required the model to call both route_intent and update_profile before a valid answer could advance the deterministic profile sequence. A missed or unclear route produced repeated questions and generic apologies. Separately, a browser's default voice could be used whenever the native model transcript did not exactly match the authoritative reply; the OS voice could be male.

## Fix
- At each customer's turn start, capture the expected field. Recover direct confirmed answers from completed transcripts at turn completion, including the exact salary phrases from the reported transcript, even if the provider omits all tools or reports unclear. Preserve model extraction for nuanced and multilingual responses. Do not invent values or force sensitive answers. After two failed interpretations, offer typed entry or explicit skip.
- Preserve grocery and dining spending focus, without assigning fictitious spending amounts. Ranking now prioritizes those categories where applicable; the reported cashback journey with example ₹1.3 lakh take-home and age 32 ranks HSBC Live+ from the existing catalogue.
- Brief friendly acknowledgements, personalized name greeting, and one next question.
- Set the native Gemini Live voice to Aoede. If native audio disagrees with the grounded script, attempt a single verified native re-render in that configured voice; never issue new business tools during rendering. On timeout use only an explicitly recognized female browser voice, never unknown or default male voices. If none is available, display the verified transcript without audio rather than switch to an unknown voice.
- Maintain previous verified card, fee objection, FAQ, consent, callback and opt-out safeguards and the 1.52-second quiet period.

## Automated checks
112 Python tests passed; 23 frontend tests passed (135 total). The new replay runs the actual WebSocket relay against a scripted provider that deliberately gives no route or profile calls for clear speech, and misclassifies the salary answer as unclear. The relay recovers Richa, cashback, grocery/dining, salaried, income, and age. It requests rendering of the correct response, blocks deliberately incorrect PCM audio, verifies one accepted native response per turn, and ranks HSBC Live+. The V6.2 adversarial tests still verify fee objection re-ranking, incorrect card rejection, application and callback consent, FAQ retrieval and opt-out. Frontend tests verify female fallback and refuse an unknown/default male voice.

## Final deployed acceptance gate
1. Upload V6.3 contents over the existing GitHub root; redeploy Render. /health must report 6.3. Hard refresh to fetch the v63 JS.
2. Say exactly: "It's Richa." / "What matters to me is cashback on grocery and food spendings." / "I'm a salaried person." Mira should acknowledge each and advance to monthly income after employment. Say "Around 1.3 lakh" and "32." Verify the profile and catalogue-grounded HSBC Live+ recommendation. Check that her voice remains female and warm throughout.
3. Say no annual fee, verify matching comparison rather than an invented or unavailable card. Ask about rewards, annual fees and eligibility. Ask for a precise guaranteed credit limit; confirm that callback is offered and can be prepared and reviewed with consent. Accept an application for a verified open match and confirm the correct name and product. Test FAQ minimum amount due. Opt-out must stop sales.
4. Test an 800ms customer pause, longer silence and explicit Interrupt Mira button. Check native voice, actual latency and microphone/audio quality in the submission browser.

## Important limitations
We have no live Gemini API key in the test environment; these are local relay and frontend logic tests, not actual hosted microphone/provider tests. Native voice configuration is explicit, but actual voice and cadence require the live check. A mismatched output may require another generation and add delay; fallback speech may be a different female voice or text-only when no recognized female browser voice is installed. Provider limits and speech transcription errors remain possible. Product catalogue remains a dated snapshot (33 records, 175 FAQs). Application and callback are captured for review, not sent to real banks or executives.
