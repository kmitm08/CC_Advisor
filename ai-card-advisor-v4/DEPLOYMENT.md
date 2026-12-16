# V6.3 upgrade — existing GitHub + Render deployment
The public repository checked on 16 Dec 2026 is https://github.com/kmitm08/CC_Advisor, branch main, containing ai-card-advisor-v4. The existing deployed app is https://aster-card-advisor.onrender.com/. Before upgrading, the deployed build may still show cached older frontend assets.

1. Download and extract V6.3, open the inner ai-card-advisor-v6.3 folder.
2. Sign into GitHub and navigate to https://github.com/kmitm08/CC_Advisor/tree/main/ai-card-advisor-v4. Select Add file > Upload files. Upload the **contents** of the extracted V6.3 folder (including public/ and tests/) directly into the existing ai-card-advisor-v4 folder. Do not upload the ZIP or create another enclosing folder.
3. Commit the replacements to main. Keep any .env/private key out of GitHub. The repo should contain app.py, engine.py, conversation.py, routing.py, catalogue.json, requirements.txt, public/ and tests/ inside ai-card-advisor-v4.
4. In Render, keep the already-working service, branch, root directory and environment variables. Choose Manual Deploy > Deploy latest commit. Existing build command pip install -r requirements.txt; start command python app.py.
5. When Live, hard refresh https://aster-card-advisor.onrender.com/. Open Card catalogue: version V6.3, 33 records, 175 FAQs. https://aster-card-advisor.onrender.com/health should report version 6.3. If not, check root directory and deployment commit; do not submit the old version.
6. For a quick upgrade, the essential changed production files are app.py, engine.py, conversation.py, catalogue.json, public/app.js and public/index.html. Keep the existing configuration and all other files.
7. Run the live release gate in MIRA_V6_3_QA.md. No API key or new service required if existing configuration works.

The older general setup instructions below are for reference only, not a second service.

# Deployment guide — V4 | GitHub + Render
No extra tool subscription needed for the intended free-tier prototype. Google API billing is separate from ChatGPT. Gemini 4 Live was listed with free-tier input and output in official pricing on the QA date; availability and usage limits depend on your project. Render offers a free Python web service. Keep paid billing disabled if zero cost is mandatory; do not enable paid upgrades. Free resources may be paused or exhausted; the demo's process-local limits are not a billing guarantee.

## 1. Download and extract
Extract the ZIP and open the inner folder ai-card-advisor-v4. You should see app.py, engine.py, conversation.py, routing.py, catalogue.json, requirements.txt, README.md, DEPLOYMENT.md, ARCHITECTURE.md, TEST_REPORT.md, public/ and tests/. Include .gitignore, .python-version and .env.example if visible. Never upload a populated .env or API key.

## 2. GitHub (browser only)
1. Sign in at https://github.com/new.
2. Repository name: aster-card-advisor. Select Public (for evaluator access). Do not add a license or initialize unnecessary files; the package includes README.
3. Create repository. On the empty repo's quick setup screen click the upload existing files link (or Add file > Upload files if initialized).
4. Drag the contents of the inner folder into the upload area, including public/ and tests/ directories. Do not upload just the ZIP or create an extra enclosing folder. Check app.py, public/index.html and requirements.txt are visible in repository root.
5. Commit the files to main with message "Initial deployment — Aster Card Advisor V4". If the UI requires a new branch/PR, merge it into main.
6. Copy the actual repository URL. Never include a secret, key, real customer data or .env. Check repository visibility is public.

## 3. Render configuration
1. Sign in at https://dashboard.render.com/; choose New > Web Service (not Static Site).
2. Link GitHub and grant access only to the intended repo, then choose aster-card-advisor. Choose main branch.
3. Service name: aster-card-advisor (or any available name). Language/runtime: Python 3; region: choose nearest offered; root directory: blank if files are at repo root.
4. Build command: pip install -r requirements.txt
5. Start command: python app.py
6. Compute instance: Free.
7. Environment variables (secret value entered only in Render):
   GEMINI_API_KEY = your actual AI Studio API key (never paste into chat or GitHub)
   GEMINI_MODEL = gemini-4-live (or the exact audio Live model ID your own API project successfully uses)
   PYTHON_VERSION = 3.12.16 (same as .python-version; optional if that file uploaded)
   MAX_SESSION_SECONDS = 360
   MAX_DAILY_SESSIONS = 30
   MAX_CONCURRENT_SESSIONS = 2
8. Advanced health check path: /health. Auto-deploy on main branch commits.
9. Deploy web service; wait until deployment is Live. Render provides PORT and HTTPS. Do not override PORT to a local port.
10. Open the assigned onrender.com URL; confirm /health reports ok. On a cold free instance idle spin-down may require about a minute to wake. No purchased domain required.

## 4. Final live validation
Do the hosted acceptance checklist in TEST_REPORT.md. Key model status "Configured · test live" means the server has a key, NOT that Google authentication has succeeded. Start voice in Chrome/Edge, acknowledge fictional details notice and give microphone access. Hear Mira. Try the weather question, Hindi/Marathi, premium verified match and complex no-match, cashback estimate, objections, callback and consent. Check the actual evaluator log.

If model connection fails:
- Render Environment: verify GEMINI_API_KEY entered on server, no leading/trailing whitespace or quotes and correct model ID; redeploy after changes.
- AI Studio: check correct API project, free-tier model access and remaining quota. Google AI Studio's web demo alone does not prove this actual application can connect using that API key. Avoid switching to paid tier just to make the demo work.
- Verify networking over HTTPS; browser microphone permission; wait for cold start. Use the Render logs for startup problems.
- If no live voice available, the sample profiles/FAQ/calculator still work but that is NOT a successful live demo.

## 5. Submission
Share the actual Render HTTPS URL (not /health), your public GitHub repository URL, and ARCHITECTURE.md (can link to file in repo). TEST_REPORT.md and SOURCE_CATALOGUE.md are optional evidence. Explain real cards are a dated source snapshot, consent-based callback/application simulation, no live issuer approval/CRM. No promise that an unverified live demonstration is working.

Official documentation:
- GitHub upload: https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository
- Render Web Services: https://render.com/docs/web-services
- Render Free: https://render.com/docs/free
- Render WebSockets: https://render.com/docs/websocket
- Python version: https://render.com/docs/python-version
- Gemini API pricing and model: https://aistudio.google.com/docs/pricing
