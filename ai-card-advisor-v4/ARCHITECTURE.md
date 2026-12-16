# Aster Card Advisor — architecture and model choice (V6)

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
    I --> J[Review fictional alias and time slot]
    J -->|Explicit confirmation| K[Simulated request and evaluator log]
    A -->|Manual form, no AI required| J
    B -->|Audio, transcript, facts, shortlist, state| A
```

## Model and architecture decisions
- **Gemini Live**: one native-audio conversational model (default configuration `gemini-4-live`; the hosting environment can override with the exact model tested in AI Studio). It handles speech understanding, speech generation, multilingual/code-switching dialogue, interruptions, conversational intent and tool-call selection. No separate speech-to-text, text-to-speech, embeddings, classifier or second paid model. The actual runtime model appears in Evaluator; configuration alone is not proof of provider connectivity.
- **Browser:** 16 kHz mono PCM audio worklet input, streamed over WebSocket; provider's PCM audio played through Web Audio. Text-entry fallback uses the same Gemini Live relay, without requesting a microphone. Input/output transcripts and sourced facts are displayed.
- **Backend:** Python aiohttp, secrets only in environment; session limits, defensive validation, tool dispatch. 12 tools: route_intent, update_profile, set_requirements, recommend_cards, lookup_card, verify_product, calculate_rewards, search_faq, answer_product, flag_unresolved, decline_handoff, prepare_followup.
- **Knowledge:** one JSON snapshot (33 records, 175 FAQs, 14 issuer/partner groups) checked 15–16 Dec 2026. Product-answer tool provides direct known fee, reward, eligibility, conditions and availability facts with sources; retrieval is deterministic, not live browsing or a vector database.
- **Matching:** positive evidence for all non-negotiables, known published age/income constraints, fee status, lender availability, and qualitative lifestyle scoring. Invite-only products can be benefit-fit but never application-ready; paused/migrated/charge references cannot be pitched. No false approval or exact credit limit. Five sample profiles can run without any model quota.
- **Exception handling:** no-verified-match and partial/unknown product answers set a backend callback-offer state, independent of the model's phrasing. Unresolved objections are declared via flag_unresolved. A callback does not require a selected or eligible card. UI fallback offers a review-confirm flow (including after microphone failure); user can decline/end, no forced booking.
- **Consent:** simulated application requires open matching known product; fictional alias only. Callback takes invented alias and preferred broad time slot. The review step is separate from confirmation. The user can decline. Records and logs are session/browser-memory only; manual HTTP simulation is stateless and returns a confirmation receipt, not a persisted CRM booking. No actual phone call, application, real PII or underwriting. 
- **Evaluator:** visible profile, match, intent, actual bounded tool results, handoff, consent and downloadable summary. Does not reveal hidden reasoning. No raw audio or transcript in export.

## Implementation limits
The catalogue is selected, not comprehensive; sources can change. A model can mishear, choose an incorrect tool or misphrase information; deterministic tools and UI fallback reduce but cannot eliminate that risk. Urgent account fraud is directed to official channels, not sales escalation. No live weather/news/issuer feed. Free-tier usage and cold-start constraints apply. Actual hosted voice/session acceptance must be verified after deployment; see TEST_REPORT.md.

## V6 release safeguards

A routed FAQ or objection must retrieve relevant evidence via product/FAQ tools. If no evidence is returned or a tool reports an unanswered detail, the turn-completion check opens the callback panel; a clarification request is allowed. The gate checks tool usage and bounded statuses, not the semantic accuracy of unrestricted model speech. A voice disconnect retains the invented alias and callback window for a fresh, explicitly confirmed no-provider request. Manual application selection is limited to positively matching, standard products. Both application and callback are simulation-only, and session history can be exported.
