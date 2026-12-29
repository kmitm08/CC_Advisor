# Restore Mira 7.0 Voice on an existing service

This code retains the original V7.0 profile, sales and recovery logic. No 7.1 dialogue guard or additional voice retry is used. The only backend differences from the saved V7.0 are a health identifier and the language tag for audio recovery.

## Update an existing V7.1 installation
1. Extract the ZIP. In the GitHub branch linked to Render, open ai-card-advisor-v4. Upload app.py here. Open the existing public folder and upload the extracted public/app.js, public/index.html and public/styles.css there. Keep the files in those exact locations. Use a single pull request or keep automatic deploys off until both uploads are complete.
2. No other files are required to restore runtime behaviour. To keep tests current, replace tests/frontend.test.cjs and remove the obsolete 7.1-only tests/test_v71.py if present. The 7.1-only dialogue_guard.py is unused. The archive also contains a clean source tree for comparison or a new repository.
3. Keep your existing working Render model, key and voice settings. Deploy latest commit from the linked branch after the changes reach that branch. A dashboard rollback can turn off auto-deploy. Verify /health, then refresh the site in a new tab.
4. Leave local backup enabled. Verified Gemini audio and cache are preferred. On mismatch the app uses an available installed voice without waiting for another Gemini call, when no translation is needed. On devices without a compatible local voice or where translation is required, the original V7.0 rendering wait can still occur. A local voice can sound different. Never assume the speaker is audible just because an audio packet arrived.
5. Run a fresh call with a test name, cashback, a salary and a fee question. Check Evaluator for turn_latency. A device_requested turn with local_voice_available should skip the second provider pass. Test Replay reply and the closing sentence. No live-provider performance figures are claimed.

# Deploying on Render

1. Extract the ZIP and commit its contents to a repository. Keep public/ and tests/ intact.
2. Connect a Render Python web service to the repository. Leave Root Directory blank if app.py is at the repository root. For a nested project, select the folder containing app.py and requirements.txt.
3. Build with `pip install -r requirements.txt` and start with `python app.py`.
4. Set GEMINI_API_KEY privately on Render and choose a GEMINI_MODEL available to your account that supports Live audio and tools. See .env.example for the configuration. Never commit credentials.
5. Deploy and check /health for version 7.0-voice. This checks the server only. Test microphone input and audible replies in an HTTPS browser session.
