# Mira 6.8 full release

1. Extract the complete ZIP into an empty folder. The top level contains app.py, requirements.txt, catalogue.json, all Python modules, public/ and tests/.
2. In the CC_Advisor repository, open ai-card-advisor-v4 on main. Upload the extracted contents together, preserving public/ and tests/. Keep app.py and requirements.txt directly inside ai-card-advisor-v4. Avoid an extra folder level. This release needs no earlier patch.
3. Commit the upload and deploy the latest commit on the existing Render service. Keep its Root Directory set to ai-card-advisor-v4. Build with `pip install -r requirements.txt` and start with `python app.py`. Keep the existing GEMINI_API_KEY and GEMINI_MODEL in Render. Never upload a populated .env file.
4. Check /health for 6.8, hard refresh the app and test both start options. The health endpoint verifies that the server is running. Live voice requires a working provider connection and microphone permission.
