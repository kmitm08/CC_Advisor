# Deploy V6.5 — existing GitHub and Render

1. Extract the ZIP and open ai-card-advisor-v6.5.
2. In the existing GitHub repository https://github.com/kmitm08/CC_Advisor/tree/main/ai-card-advisor-v4 upload **the contents of the folder**, not a nested folder. Replace app.py, **languages.py (new and required)**, engine.py, routing.py, conversation.py, catalogue.json, public/app.js and public/index.html at a minimum; also update the documentation and tests for submission.
3. The ZIP intentionally contains only current documentation; old report files left in GitHub after a browser upload are harmless but may be removed from the repository for cleanliness. Keep README.md, ARCHITECTURE.md, DEPLOYMENT.md, SOURCE_CATALOGUE.md, MIRA_V6_5_QA.md and the full tests/ folder.
4. Commit to main. Never commit a populated .env or API key.
5. In your existing Render service, keep current root directory ai-card-advisor-v4, branch, build/start commands and GEMINI_API_KEY / GEMINI_MODEL environment variables. Choose Manual Deploy > Deploy latest commit.
6. Check https://aster-card-advisor.onrender.com/health — version must be 6.5. Then hard-refresh https://aster-card-advisor.onrender.com/ with Ctrl+Shift+R. The catalogue contains 33 records and 175 FAQs.
7. Run the actual live acceptance checklist in MIRA_V6_5_QA.md. Submit the actual app URL, public GitHub URL and architecture note.

Existing commands: build `pip install -r requirements.txt`; start `python app.py`. No new service or API key is required, but a verified-speech fallback uses another native Gemini connection and can consume provider quota. Keep paid billing disabled if zero spend is required. Configured key/model is not proof of provider connectivity. The app never submits a real application or contacts a real bank/executive.
