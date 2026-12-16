# Mira 7.0 | Release checks

133 Python tests and 30 frontend tests passed locally. The tests use scripted Gemini events and a browser logic harness. They verify message handling and audio packet delivery. Live microphone accuracy, spoken quality, quota and end-to-end response times remain unverified.

## Hosted checks
1. Confirm /health shows 7.0. Hard-refresh and say a short name immediately after the greeting. Check both transcript bubbles. Try Tap to speak on a quiet microphone.
2. Leave the microphone open for ten seconds. Expect one repeat request. After another ten seconds of listening, expect an executive callback time question. Give a time and name, review and confirm or decline. No external call is placed.
3. Start fresh. Give a name and cashback preference. Answer age and occupation together. Check both profile fields and the next income question. Switch between English, Hindi, Hinglish and Marathi by voice and dropdown. Check that the same recommendation persists through fee questions.
4. Ask two unresolved questions. Verify the time question. Check a supported FAQ, card objection and application review in a separate run.
5. Compare ten or more turns in Evaluator. browser_first_audio measures from microphone submission to first packet received, excluding detection and device playback. provider_ms includes the upstream round trip and tool handling. render_ms measures a second voice pass. A timeout event flags recovery. Verified text may appear alone if speech fails validation or the provider is unavailable.

## Start screen
Start with a first name in voice and text modes. Verify Mira greets the customer and asks for card preferences. Start again with the field blank and check that Mira asks for a name. The automated relay test covers English, Hindi, Marathi and Hinglish with a scripted provider.

## Audio and latency checks

The relay tests include two scripted 13-turn sessions with the same repeated question and an invalid model response. Without a local voice, one separate speech generation was reused on the following eleven questions. The local voice case required zero additional speech requests. This synthetic workload tests cache behaviour only. Other checks cover a mocked 429, missing audio, mismatched wording, local voice selection, echo suppression, and microphone recovery. No real provider latency was measured.

For a live check, compare voice and text starts, Hindi and Marathi switches, a card pitch, fee objections and a callback. In Evaluator, export the session and inspect turn_latency, browser_first_audio and device_audio_start. The backup checkbox can be disabled before connecting to keep Gemini as the only voice. Missing compatible voices or unavailable Gemini can still cause a text-only turn.

## V7.0 checks

Automated scenarios cover a Hindi exit during slot selection, callback review and application review, separation of fee objections from goodbyes, the Aster introduction in four languages, pause and resume, and disconnect after audio ends. Local tests use simulated provider and browser events. Test on the target device for visual layout and microphone recognition. On a narrow screen, confirm the transcript scrolls independently and Pause, Resume, Finish speaking and End call remain accessible. Pause does not extend the configured session limit.
The audio recovery test uses a scripted Hindi response delayed by 1.6 seconds. The seven-second primary deadline may extend by up to five seconds for active streams. The secondary request has an independent nine-second budget. Hosted audio still needs verification.

## Additional checks
End during playback or with an open callback offer. Expect an immediate disconnect without a jump to the callback form. Restart on the same page. For a student, test both stipend answers and check that any monthly amount stays separate from employment income. After starting voice, speak without touching the controls. Short replies need about 840 ms of quiet and longer answers about 920 ms. The relay can process a complete response on generationComplete before the final turnComplete signal. Upstream processing, rendering and network time are additional.
