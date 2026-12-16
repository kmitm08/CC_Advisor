# Mira 6.7 | Release checks

126 Python tests and 27 frontend tests passed locally. The tests use scripted Gemini events and a browser logic harness. They verify message handling and audio packet delivery. Live microphone accuracy, spoken quality, quota and end-to-end response times remain unverified.

## Hosted checks
1. Confirm /health shows 6.7. Hard-refresh and say a short name immediately after the greeting. Check both transcript bubbles. Try Tap to speak on a quiet microphone.
2. Leave the microphone open for ten seconds. Expect one repeat request. After another ten seconds of listening, expect an executive callback time question. Give a time and name, review and confirm or decline. No external call is placed.
3. Start fresh. Give a name and cashback preference. Answer age and occupation together. Check both profile fields and the next income question. Switch between English, Hindi, Hinglish and Marathi by voice and dropdown. Check that the same recommendation persists through fee questions.
4. Ask two unresolved questions. Verify the time question. Check a supported FAQ, card objection and application review in a separate run.
5. Compare ten or more turns in Evaluator. browser_first_audio measures from microphone submission to first packet received, excluding detection and device playback. provider_ms includes the upstream round trip and tool handling. render_ms measures a second voice pass. A timeout event flags recovery. Verified text may appear alone if speech fails validation or the provider is unavailable.

## Start screen
Start with a first name in voice and text modes. Verify Mira greets the customer and asks for card preferences. Start again with the field blank and check that Mira asks for a name. The automated relay test covers English, Hindi, Marathi and Hinglish with a scripted provider.
