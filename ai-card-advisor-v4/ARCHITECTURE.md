# Aster Card Advisor — architecture and model choice (V6.3)

## Objective
A real-time, multilingual, needs-based credit-card sales interview prototype, blending conversational AI with grounded deterministic product matching, fee/reward explanations, exception handling and simulated human handoff. It is independent of any issuer.

```mermaid
flowchart TD
    A[Customer in browser: mic or typed input] <-->|PCM streaming and control messages| B[Python aiohttp relay on Render]
    B <-->|Secure Gemini Live WebSocket| C[Gemini Live native audio model]
    C -->|Function calls| B
    B --> D[Intent policy and session state]
    D --> E[Deterministic matching and eligibility]
    D --> F[Product answer and FAQ retrieval]
    D --> G[Reward calculator]
    E --> H[(Editable official-source catalogue)]
    F --> H
    G --> H
    D --> I[Unresolved gap / callback offer]
    I --> J[Review first name and time slot]
    J -->|Explicit confirmation| K[Simulated request and evaluator log]
    A -->|Manual form, no AI required| J
    B --> L[Verified script / completed turn audio gate]
    L -->|Approved audio or browser speech script, facts, shortlist, state| A
```

## Model and architecture decisions
- **Gemini Live**: one native-audio conversational model (default configuration `gemini-4-live`; the hosting environment can override with the exact model tested in AI Studio). It handles speech understanding, speech generation, multilingual/code-switching dialogue, conversational intent and tool-call selection. No additional paid AI service. Gemini Live explicitly selects Aoede. If initial audio does not match the verified script, one native re-render is requested. A recognized female browser voice is a bounded last resort; if unavailable show the verified text. Discovery scripts are localized for supported languages; business fallback facts remain canonical English. The actual runtime model appears in Evaluator; configuration alone is not proof of provider connectivity.
- **Browser:** 16 kHz mono PCM audio worklet input, streamed over WebSocket; manual local voice activity detection (1.52 seconds of quiet), verified provider PCM played through Web Audio after turn completion, otherwise a single native re-render, followed only when necessary by a recognized female browser voice or text. Playback and microphone capture are mutually gated; an explicit interrupt button ends playback. Text-entry fallback uses the same Gemini Live relay, without requesting a microphone. Input/output transcripts and sourced facts are displayed.
- **Backend:** Python aiohttp, secrets only in environment; session limits, defensive validation, tool dispatch. 12 tools: route_intent, update_profile, set_requirements, recommend_cards, lookup_card, verify_product, calculate_rewards, search_faq, answer_product, flag_unresolved, decline_handoff, prepare_followup.
- **Knowledge:** one JSON snapshot (33 records, 175 FAQs, 14 issuer/partner groups) checked 15–16 Dec 2026. Product-answer tool provides direct known fee, reward, eligibility, conditions and availability facts with sources; retrieval is deterministic, not live browsing or a vector database.
- **Matching:** positive evidence for all non-negotiables, known published age/income constraints, fee status, lender availability, and qualitative lifestyle scoring. Invite-only products can be benefit-fit but never application-ready; paused/migrated/charge references cannot be pitched. No false approval or exact credit limit. Five sample profiles can run without any model quota.
- **Exception handling:** no-verified-match and partial/unknown product answers set a backend callback-offer state, independent of the model's phrasing. Unresolved objections are declared via flag_unresolved. A callback does not require a selected or eligible card. UI fallback offers a review-confirm flow (including after microphone failure); user can decline/end, no forced booking.
- **Consent:** simulated application requires open matching known product; customer first name. Callback takes first name and preferred broad time slot. The review step is separate from confirmation. The user can decline. Records and logs are session/browser-memory only; manual HTTP simulation is stateless and returns a confirmation receipt, not a persisted CRM booking. No actual phone call, submitted application or underwriting; no contact number or sensitive identifiers are collected. 
- **Evaluator:** visible profile, match, intent, actual bounded tool results, handoff, consent and downloadable summary. Does not reveal hidden reasoning. No raw audio or transcript in export.

## Implementation limits
The catalogue is selected, not comprehensive; sources can change. A model can mishear, choose an incorrect tool or misphrase information; deterministic tools and UI fallback reduce but cannot eliminate that risk. Urgent account fraud is directed to official channels, not sales escalation. No live weather/news/issuer feed. Free-tier usage and cold-start constraints apply. Actual hosted voice/session acceptance must be verified after deployment; see MIRA_V6_3_QA.md.

## V6.2 release safeguards

The relay rejects stale voice clients, disables provider automatic endpointing, and recognizes one active generation per completed customer turn. The backend selects the next profile question and grounded reply from verified catalogue and tool results. Provider audio is buffered and played only when its completed transcript matches the verified script after normalization; otherwise the script is sent to the browser speech engine. Ungrounded recommendations are never released on that path. Explicit fee refusal changes the non-negotiable annual fee to zero before re-ranking. Known unresolved questions open specialist review; the customer must consent to any recorded lead. Opt-out stops the sales flow. This is not an actual booking or application.

Tradeoffs: the endpoint delay and output buffering increase latency, with an explicit interrupt control rather than automatic barge-in. Native voice continuity and multilingual product speech are not guaranteed on fallback. Test the deployed release with the real microphone/provider before submission.

## V6.3 discovery recovery
The backend snapshots the next expected profile field when a turn starts. Once the provider supplies the input transcript, an unambiguous answer to that field can update the profile even when model routing or extraction fails. Uncertainty is never treated as an answer; after repeated unclear speech the customer can type or opt to skip. Confirmed grocery/dining/other focus categories contribute qualitative ranking without assuming spend amounts. The native speech re-render cannot modify profile or prepare leads; the same factual script validation applies.
