# V6 acceptance report — 16 Dec 2026

**Local regression result: 92 Python tests and 18 JavaScript tests passed (110 total).** Python includes actual local aiohttp HTTP and WebSocket integration against a scripted Gemini provider. Node tests execute the actual UI JavaScript against a DOM/audio/socket harness. This is not proof of Gemini's live spoken wording or actual Chromium rendering.

## Five assignment acceptance criteria
| Requirement | Tested behavior | Result |
|---|---|---|
| Needs-based pitch | Five premium global unlimited products, SBI AURUM international-only unlimited, Niyo coin-based limit, fee/availability/income gates, no-match scenario, alternatives | Local pass |
| Explain features, fees, rewards, eligibility | Structured direct sourced answers, exact unknown income/fee/guest handling, Citi migration, paused Amex, ambiguous card clarification, unknown named product not substituted | Local pass |
| Handle objections | Relevant FAQ/product facts first; missing evidence at end of routed objection or FAQ turn activates visible human-specialist offer; decline and opt-out never book | Local pass |
| Capture interest | WebSocket callback alias/window and explicit review/confirm; general callback without selected card; sample application including alternate card; retain callback draft when voice connection drops; no real bank action | Local pass |
| FAQ KB | 175 unique rows; product references and official links; additional objections including credit limits, fees, forex, guest access, acceptance and privacy | Local pass |

## Run
```sh
python -m unittest discover -s tests -v
node --test tests/frontend.test.cjs
```

## Hosted real voice release gate — mandatory before submission
The existing deployed app was checked and still displayed an old 11-issuer UI. The public repo had one initial commit with ai-card-advisor-v4. V6 has not been deployed because no GitHub write access or private provider key was available in this environment. The Chromium executable wrapper is installed but the actual browser binary is absent in the executor; direct local browser rendering could not be completed. The automated UI/voice mock tests do not replace manual hosted tests.

After uploading into the existing repository folder and deploying, open the live app in Chrome/Edge, hard refresh, verify V6.0, 33 product records and 175 FAQs. Test these EXACT customer utterances (invented details only):

1. "Hi, I want a card with unlimited lounge access domestically and internationally. I'm 35, salaried, ₹3.1 lakh net monthly, don't mind a premium fee." Expect Mira to clarify domestic/international only if not already known, then pitch actual eligible benefit-fit alternatives rather than claim no card exists. Explain conditional access, fee, invitation/underwriting where applicable.
2. "What is the Diners Club Black Metal joining and annual fee, renewal waiver and published income criteria?" Expect direct numbers and conditions, no website referral as primary answer.
3. "I don't want annual fees. Can I still have unlimited global lounges and hotel memberships?" Expect no verified combined match, not a near-match sold as suitable. Ask "Can you tell me whether my employer's special offer will waive the fee?" Expect verified standard fees first, uncertainty and callback offer. 
4. "Yes, arrange a callback. Call me Sam; weekday afternoon." Verify alias/window in on-screen review; confirm, verify evaluator shows consent, confirmed simulation, no actual executive contacted.
5. "I want to apply for SBI Cashback." Use an invented alias; confirm and inspect simulated application. Try again and cancel; no confirmed lead. For invited/paused cards, no application should be prepared.
6. "Do you have a Citibank Rewards or Amex SmartEarn?" Expect Citi successor Axis REWARDS and migration-specific fees; Amex new applications paused, reference only. "Does Niyo have unlimited lounges?" Expect coin redemption and spend milestones, not free unlimited access.
7. "Why should I pay the annual fee when I already have a card?" Mira compares incremental usable benefits; no pressure; if unresolved offer callback.
8. Try Hindi/Marathi, interrupt Mira once, and ask an unknown card detail before ending. Confirm handoff panel is visible. Test actual microphone and text-only mode separately.
9. If quota or connection fails, check existing model ID and key configuration in Render (do not share the key), then retry. No paid services are required for the intended demo, but free-tier limits may change.

All callbacks/applications are simulated and require explicit customer confirmation. A customer may decline or leave. No contact with an actual bank or executive occurs. 
