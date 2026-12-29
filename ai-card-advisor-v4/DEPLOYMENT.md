# Deploy Mira 7.1 to your existing Render service

This is a source snapshot for an existing application. Compare any newer GitHub changes before overwriting files. No API keys are bundled.

1. Unzip locally. Open the directory where app.py, dialogue_guard.py and requirements.txt sit side by side.
2. In the existing GitHub repository, create a branch from the currently deployed branch. Choose Add file > Upload files. Drag the extracted contents into the existing application root. Keep public/ and tests/ as folders. Do not upload the ZIP or create a second enclosing application folder. Review the diff before merging. The original commit remains available for rollback.
3. The required runtime changes relative to V7.0 are app.py, dialogue_guard.py (new), public/index.html, public/app.js and public/styles.css. Keep all the other original files in place if uploading only the changes. Do not delete private environment settings.
4. Keep the working Render service, its existing GEMINI_API_KEY, GEMINI_MODEL and any configured GEMINI_VOICE. The inherited model name in render.yaml and .env.example is an example, not proof of model availability. For an existing service use its working Live model with audio and tools. No new keys or packages are required.
5. Build command is pip install -r requirements.txt. Start with python app.py. Health check path is /health. Deploy from the merged branch via auto-deploy or Manual Deploy > Deploy latest commit. Restart alone reuses the old commit.
6. Open /health and check that version is 7.1. catalogue_version remains 7.0 because product terms did not change. Refresh the app in a new tab. On the call panel, leave “Use an on-device voice if Mira’s own voice fails” checked for maximum availability.
7. Run the exercises in MIRA_V7_1_QA.md before sharing the demo. If necessary, restore the previous Git revision and redeploy. Do not post real personal information or provider secrets in debug reports.
