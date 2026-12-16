# Aster Card Advisor — V7.0
 
Customers may enter a first name before starting. Mira then asks about card preferences. If the field is blank, she asks for a name aloud.

A real-time, multilingual credit card sales agent for an interview assessment. Mira uses Gemini Live, a curated official-source catalogue of 33 card records and 175 FAQs, deterministic product matching, and consent-based application/callback requests. No issuer underwriting, real application, bank contact or real booking is performed.

## Assignment workflows
1. Discover customer name, benefit preference, occupation, approximate income and age, and clarify travel priorities where needed.
2. Recommend eligible catalogue-backed products; answer fees, rewards, features, eligibility and conditions from the structured catalogue.
3. Handle objections by updating constraints and recomputing matches; offer a specialist callback for unresolved issues.
4. Capture interest, reuse name, collect preferred callback slot, prepare and review a consent-based request.
5. Answer common questions from the 175-entry FAQ knowledge base.

## Conversation approach
The native Gemini model handles natural dialogue; missing routing or profile tool calls are not fatal. Clear confirmed speech falls back to backend interpretation, and ordinary safe conversation can keep the model's native audio. Recommendations and product facts remain catalogue-backed. Language is selected per turn from the input transcript or via the live selector; the same profile persists when switching. Hindi, Marathi and Hinglish have local discovery templates and common verified card pitches; other supported languages use native Gemini translation. The translation guard checks product identity, numerical facts and important terms, not complete semantic equivalence. A verified script can be read in the same configured Gemini voice by a separate speech-only session, rather than polluting the main conversational context. When native speech fails verification, the optional backup reads verified text with a recognised on-device female voice. It is enabled by default and may sound different. If no compatible local voice is available, Mira attempts a separate Gemini speech pass. Text remains visible if both routes fail. A silent turn prompts a repeat, then a callback time after two misses. Microphone and playback are mutually gated with 1-second endpoint silence and an explicit interruption button.

## Run locally
Python 3.12 (see .python-version). In this directory:
```sh
python -m venv .venv
# Windows: .venv/Scripts/Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Set GEMINI_API_KEY and GEMINI_MODEL privately.
python app.py
```
Open http://localhost:8000 in Chrome/Edge. Optional `GEMINI_VOICE` defaults to Aoede. If no key is configured, sample profiles, catalogue/FAQ search, reward calculators and manual simulated requests still work.

## Deploy
See DEPLOYMENT.md. Existing Render configuration and repository root are unchanged. /health must show version 7.0. Frontend asset URL version is 70.

## Repository
- `app.py`: WebSocket relay, native audio and verified rendering, session state and tools.
- `conversation.py`: profile progression, targeted transcript recovery, grounded reply generation and validation.
- `languages.py`: script detection, language switching and translation validation.
- `routing.py`: model-declared intent policy plus conservative explicit-intent recovery.
- `engine.py`, `catalogue.json`: product matching, eligibility, FAQ retrieval, calculations, consent validation and source facts.
- `public/`: UI, microphone worklet and audio playback.
- `tests/`: executable local tests and optional real provider/browser smoke tests.
- `ARCHITECTURE.md`, `SOURCE_CATALOGUE.md`, `MIRA_V7_0_QA.md`: current submission documentation.

## Testing
```sh
python -m unittest discover -s tests -q
node --test tests/frontend.test.cjs
```
Local automated suite: 133 Python tests and 30 frontend tests. The Evaluator records provider time, separate render time and first audio time by turn and language.

For the final real-provider smoke test, set your own private API key and run `python tests/live_provider_smoke.py`. This consumes provider quota. The local mock provider tests do not certify hosted microphone quality, real model connectivity or voice fidelity. See the current QA report.

## Running a call

Mira introduces herself as part of Aster Card Advisor. Live messages scroll inside the transcript above the controls. Pause suspends the microphone and playback. Resume continues the session. The server session timer still runs while paused. Finish speaking sends the current utterance. Interrupt Mira stops her current playback. End call ends the session or presents an outstanding request for review or cancellation. A clear spoken goodbye closes after Mira’s final reply and discards unconfirmed requests.
