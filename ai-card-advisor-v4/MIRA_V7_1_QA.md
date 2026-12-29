# Mira 7.1 | Check the hosted call

Use synthetic details and a fresh page. The app remains an interview demo. No real bank application or callback is made.

## A two-minute script

1. Leave the first name empty. Start the conversation, grant microphone access and listen to the greeting. Tap Replay reply after it ends. It should play once without adding a second turn.
2. Say “I love cricket.” Expect a brief acknowledgement and a return to the first name. Check the missing fields in Customer profile.
3. Say “My name is Richa”, then “Cashback”. When asked age and occupation, answer only “I am 32.” Check that occupation remains open.
4. Say “I'm salaried.” When asked for income, try “The cricket score is 33” twice. There should be no invented income, advance to a personal recommendation or callback triggered by these tangents.
5. Ask “What is the annual fee for SBI Cashback?” Check that a verified answer does not overwrite your profile. Then say “I earn 12 lakh annually.” Listen for a monthly take-home question. Give “Eighty thousand a month” or explicitly decline. Check the remaining details and recommendation.
6. Say “Goodbye.” Check that the microphone stops and the call closes. Start a separate student case, say “I get 120000 per year” and verify a monthly stipend clarification.
7. Repeat selected turns in Hindi or Marathi. Check language, product names, numbers and fee conditions. Speech recognition and local voices vary by device.

## If sound is missing

- Check media volume and output device. Tap Enable sound if the browser suspended audio. Replay reply uses in-memory Gemini audio. Read aloud on device deliberately invokes an installed local voice when no playable audio is available. Replay is for the latest active-call answer only.
- Keep the backup checkbox on for reliability. Only compatible installed voices are used. A local voice may sound different. If no local voice exists, install a matching voice on the device. With backup off an unsuccessful Gemini speech pass can result in text only.
- Evaluator > Export session summary records turn_latency, primary_error, first_render_error, render_error, silent_pcm, device_audio_start and device_voice events as applicable. A packet arrival does not prove sound reached a speaker. The export can contain profile and tool data. Use synthetic profiles and redact before sharing.
- A 429 on the renderer indicates a quota/rate issue. That turn does not immediately retry a quota error. Fresh Gemini render sessions may increase latency and quota consumption. If the whole primary session fails, reconnect after resolving configuration or quota.

## Verification scope

Run python -m unittest discover -s tests and node --test tests/frontend.test.cjs from the repository root. Tests simulate Gemini, audio frames and browser events. They include refusal, invalid profile writes, a repeated tangent, annual amounts, spoken number words, a factual detour, missing speech, rendering retries, quota, silent PCM and manual replay. They do not certify real voice quality, live connectivity, microphone hardware or every free-form utterance. tests/browser_smoke_manual.py requires Playwright and Chromium. tests/live_provider_smoke.py consumes your own live provider quota.
