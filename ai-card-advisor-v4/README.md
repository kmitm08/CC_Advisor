# Aster Card Advisor | Mira 7.1

Mira is a multilingual voice assistant for choosing a credit card. Gemini Live handles speech and dialogue. Python checks product claims against 33 catalogue records and retrieves answers from 175 FAQs. Applications and callbacks are demonstrations. No information is sent to a bank.

**Quick review** — Start with a sample profile without an API key, or configure Gemini for voice. Try a 21-year-old student looking for grocery cashback. Decline the stipend question, ask about fees, then switch to Hindi. End the call and start again without refreshing.

## Assignment workflows
1. Discover customer name, benefit preference, age and occupation together, then income or an optional student stipend, and clarify travel priorities where needed.
2. Recommend matching catalogue-backed products; answer fees, rewards, features, eligibility and conditions from the structured catalogue.
3. Handle objections by updating constraints and recomputing matches; offer a specialist callback for unresolved issues.
4. Capture interest, reuse name, collect preferred callback slot, prepare and review a consent-based request.
5. Answer common questions from the 175-entry FAQ knowledge base.

## Conversation approach
Gemini can acknowledge a harmless tangent in a short sentence. Python checks the proposed reply, uses the current profile to supply the next question and keeps explicit refusals separate from missing details. The browser shows remaining fields. A brief social remark does not count as missing audio. These checks use heuristics. Ambiguous wording can require another question, particularly when the provider transcribes mixed-language amounts or names.

For approved speech the updated browser prioritises Gemini, including cached audio and an isolated same-voice render. A bounded retry can recover selected rendering failures. Compatible local voices are a last resort when enabled. Replay uses the latest response in memory. No new paid service is required. Read DEPLOYMENT.md and MIRA_V7_1_QA.md before the live demo.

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
See DEPLOYMENT.md. Use the directory containing app.py as the service root. /health must show version 7.1. Frontend asset URL version is 71.

## Repository
- `dialogue_guard.py` checks proposed profile edits, derives pending fields and builds brief redirects.
- `app.py`: WebSocket relay, native audio and verified rendering, session state and tools.
- `conversation.py`: profile progression, targeted transcript recovery, grounded reply generation and validation.
- `languages.py`: script detection, language switching and translation validation.
- `routing.py`: model-declared intent policy plus conservative explicit-intent recovery.
- `engine.py`, `catalogue.json`: product matching, eligibility, FAQ retrieval, calculations, consent validation and source facts.
- `public/`: UI, microphone worklet and audio playback.
- `tests/`: executable local tests and optional real provider/browser smoke tests.
- `ARCHITECTURE.md`, `SOURCE_CATALOGUE.md`, `MIRA_V7_1_QA.md`: current submission documentation.

## Testing
```sh
python -m unittest discover -s tests -q
node --test tests/frontend.test.cjs
```
Local automated suite: 143 Python tests and 34 frontend tests. The Evaluator records provider time, separate render time and first audio time by turn and language.

For an optional live provider test, set your own private API key and run `python tests/live_provider_smoke.py`. This consumes provider quota. The local mock provider tests do not certify hosted microphone quality, real model connectivity or voice fidelity. See the current QA report.

## Running a call

Mira introduces herself as part of Aster Card Advisor. Live messages scroll inside the transcript above the controls. Pause suspends the microphone and playback. Resume continues the session. The server session timer still runs while paused. Finish speaking sends the current utterance. Interrupt Mira stops her current playback. End call disconnects immediately and clears unconfirmed requests. A clear spoken goodbye closes after Mira’s final reply and discards unconfirmed requests.
