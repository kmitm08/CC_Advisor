# Aster Card Advisor — architecture (V7.1)

```mermaid
flowchart TD
    A[Browser microphone or typed input] <-->|WebSocket, 16kHz PCM| B[Python aiohttp relay]
    B <-->|Gemini Live, pinned native voice| C[Conversational model]
    C -->|Verified tools and input transcript| D[Session state and intent recovery]
    D --> E[Profile discovery and targeted matching]
    D --> F[Product answers and FAQ retrieval]
    D --> G[Callback and application review]
    E --> H[(33 card / 175 FAQ knowledge base)]
    F --> H
    D --> I[Grounded response and native audio validation]
    C --> I
    I -->|Reuse or regenerate verified speech| J[Same voice render]
    L --> A
    J -->|No usable audio| L[Optional local voice]
    I -->|Validated audio / text| A
    J -->|Validated audio or verified text| A
    G -->|Explicit on-screen confirmation| K[Session-only recorded request]
```

## Design
- Gemini Live is the speech understanding and generation provider. The main conversation is not contaminated by internal speech rendering instructions. Native conversational speech is allowed for safe ordinary chat and validated variations of discovery questions. Product facts must agree with the authoritative script before audio is released. Localized speech can pass when product identity, numeric amounts, percentages and important qualifiers are preserved; the checks are not a proof of full semantic equivalence. Native audio is reused when it passes validation.
- The browser sends mono microphone PCM, uses local 1-second quiet endpoint detection and prevents microphone/playback overlap. Explicit Interrupt Mira stops playback. The same pinned Gemini voice (Aoede by default) is requested for both conversational and isolated rendering sessions. The 7.1 browser sets prefer_native. After a mismatch it prefers cached verified audio or a separate same-voice Gemini render. Certain transient output failures get one more attempt within the same time budget. If needed, the optional device voice reads verified text and may sound different. Text remains visible if both routes fail.
- The relay uses a deterministic conversation profile with known/declined fields, approximate age interval, travel focus and spending preferences. Explicit answers and recognizable requests can be recovered from the input transcript even if the model omits a route/profile tool; independent known-card and FAQ recovery prevents repeated apologies. Missing input triggers a repeat prompt, followed by a callback question after two misses.
- Recommendations require verified hard requirements, product availability and known published eligibility constraints. Broad travel needs are clarified before a pitch. A qualitative ranking uses confirmed lifestyle and benefit priorities without inventing spend. Dated structured facts and source links are visible. No live issuer underwriting, no individualized eligibility guarantee.
- Unresolved card questions and objections produce a callback offer. The customer may decline; application/callback requests are reviewed and explicitly confirmed. A first name and approximate profile are optional; no phone, PAN, Aadhaar, OTP or actual documents are required. Requests are recorded in the demo session, not sent to an actual bank or executive.

## Tradeoffs
This replaces rigid dependence on a single route tool, not the catalogue or grounding. A separate rendering connection is only used when exact verified speech is not available from the conversational model; it may add latency and consume provider quota. The transcript stays available even when speech fails. Language is detected on every turn or explicitly selected without resetting the profile. English, Hindi, Hinglish, Marathi, Tamil, Telugu, Bengali, Gujarati, Kannada, Malayalam, Punjabi and Urdu are selectable, subject to real provider support and transcription accuracy. Common Hindi, Hinglish and Marathi pitches have deterministic local templates. Other translations use the provider and guard; if they cannot be verified, the canonical text is a safe fallback. The Evaluator records milliseconds from end of input to provider completion, render duration and first audio. Microphone capture resumes immediately after playback. Tap to speak bypasses the volume threshold. The catalogue is a dated snapshot; free provider quota/cold starts and noisy microphones remain practical limits. Native voice and actual hosted response time require real-browser acceptance testing.

## Voice turn recovery

The browser starts a speech turn after three qualifying frames or a tap. It holds a short pre-roll and ends after a second of quiet. A ten-second listening timer sends an idle event when the microphone is active and the customer is neither speaking nor typing. The relay allows 450 ms for late input when a turn ends without a transcript. A seven-second provider deadline recovers the available transcript on stalled turns. Verified repeated prompts can reuse session audio. The separate speech stage can add up to nine seconds before a text fallback. Timing events report server and browser delays separately. After two consecutive misses the callback question pauses idle reminders. A slot and name are collected for review. No external call is placed.

## Timing and audio delivery

A completed greeting or profile prompt can begin playing once its transcript matches the current verified question. Card pitches and financial answers retain the final verification step. Recommendation and FAQ tool responses sent to Gemini omit duplicate rows when an approved script exists. Full catalogue data remains on the server and in the UI. Up to eight short verified replies are cached in memory per session, keyed by language and script. The backup voice request has its own nine-second deadline. This does not bound total latency. No additional service credentials are needed.

Evaluator events distinguish primary failures, renderer error codes, script mismatches, missing audio, device speech and timeouts. Browser first audio measures packet arrival. Device audio start measures the browser speech start event. Neither is a measurement of audible speaker output.

## Call decisions

Before interpreting a profile answer or a callback slot, the relay checks the customer transcript for an explicit end request. It restores the pre-turn state, drops pending requests and sends one final reply plus an end_call signal. The client shuts off microphone capture, lets the farewell finish and disconnects. Confirmed session records remain in the summary. A fee objection or a declined callback alone does not end a call. Explicit human requests and two consecutive misses lead to time selection. Application preparation requires a specific available match, while recording either request needs on-screen confirmation. These actions are confined to the demo.


## Changes in 7.1

The 7.1 client requests native-first rendering. Legacy clients without prefer_native can still use the earlier local-first protocol. A failed verification never authorises an incorrect product script. Replay uses in-memory frames for the most recent reply. The local reader accepts only localService voices, matches the language and ranks preferred names first.

The server checks update_profile evidence and explicit skips, recomputes pending_fields, and restricts recommendation output while essential information remains unresolved. A short checked social acknowledgement can be combined with a question selected by Python. The separate audio-miss counter only increments for missing speech. Account safety, opt-out and explicit close take priority.
