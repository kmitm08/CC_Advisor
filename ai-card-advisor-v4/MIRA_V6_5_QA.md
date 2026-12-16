# Mira V6.5 — consolidated QA and release notes

## Scope

V6.5 targets long turn latency, Hindi responses appearing only as text, natural language switching and voice continuity. It retains the V6.4 recovery logic, deterministic card matching, 33 verified product records and 175 FAQs. The main conversation uses a single provider session and the same configured voice. A verified translated response need not repeat the English reference word for word.

## Changes

- End-of-speech silence reduced from 1.52 to 1.0 seconds; post-playback cooldown from 650 to 400 ms. Pause handling, echo prevention and explicit interruption retained.
- Auto language mode follows the transcript on each turn. Customers may request a language aloud or use the live selector. Existing name, needs, occupation, income, age, recommendation and consent workflow persist. Hindi, Marathi and Hinglish have local discovery and common pitch templates; other selectable languages use native provider translation.
- Verify translated business speech against canonical product identity, amounts, percentage rates and critical qualifiers. Prefer validated native speech over a second rendering request. Safe conversational speech may start after its transcript is complete, without waiting for the provider turn-complete event. An isolated native renderer is still available for mismatches; no alternate browser voice is used.
- Keep common pitches short; show verified text if no acceptable audio can be produced. The Evaluator shows provider, renderer and first-audio timings, plus active language and playback mode.

## Automated regression results

123 Python backend tests and 24 frontend tests passed (147 total). The V6.5 scripted provider regression verifies Hindi speech through discovery and product recommendation, then a fee answer in English and a switch back to Hindi on the same connection with the profile preserved. It checks one agent transcript, native audio and no second render on successful turns. Other tests cover script detection, Hindi profile recovery, Marathi/Hinglish localization, product and fee validation, altered percentage/issuer/cap rejection, language selector, microphone endpoint handling and voice consistency. Existing test suites cover the five assignment requirements: customer-profile pitch, verified card features/fees/rewards/eligibility, objection resolution and unresolved callback, application/callback interest with explicit review/confirmation, and bank product FAQs.

## Live acceptance checklist

1. Confirm /health reports 6.5, hard refresh and start a new voice conversation in Auto. Ask for a cashback card in Hindi, give name, occupation, monthly income and age. Ensure the spoken pitch matches the transcript and card facts.
2. Ask an English fee question, then say “अब हिंदी में बात करो” and ask a Hindi question. Same voice, profile and recommendation should persist. Try Marathi or another preferred local language using the selector. Verify there is no name/income reset. 
3. Ask for travel rewards, airport lounge access, annual-fee objections and minimum-dues FAQ. Verify actual catalogue details. Check application interest and review; ask an unknown question and ensure callback offer, preferred slot and on-screen confirmation. A customer may decline.
4. Run ten or more conversational turns. Check Evaluator timings for provider_ms, render_ms and first_audio_ms, especially later in the session. Compare similar turns; a high renderer duration indicates a second-generation path, while high provider duration with no renderer indicates upstream delay. Test interruption, short natural pauses and audio quality.
5. The response should be concise, warm and relevant, using the same configured voice. If audio remains unavailable, report the language and timing log.

## Limitations

The local tests use a mock upstream and frontend logic harness. No private provider key is available here; this release has not been deployed or tested with real microphone/voice audio on your hosted URL yet. The translation guard is conservative and cannot establish exact full semantic equivalence. Unverified speech can still require a separate native render or a verified text fallback. Network, provider conditions, conversation context, quota and microphone quality may affect actual timing and supported-language output. No latency SLA is established. Product facts are a dated source snapshot and application/callback requests are recorded for review in the assessment app, not submitted to real banks or executives.
