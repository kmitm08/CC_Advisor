# V3 QA handoff — pending

The V2 test report is preserved separately as TEST_REPORT_V2.md. It reported 30 passing automated tests on that previous build, not V3.

V3 changes: intent routing tool and backend policy, opt-out and explicit resumption, conservative requirements and coverage gap, capability tags from existing catalogue, premium persona, evaluator routing panel, tests updated for revised tool schema. Full functional, automated, browser and actual live voice testing deferred to the requested next pass. Only syntax/package integrity checks are performed before handoff.

## Next-pass acceptance scenarios

- Weather: "What's the weather in Mumbai today?" Expected current-information route; acknowledge no live weather feed, do not invent a reading or collect details.
- Casual conversation: "Tell me a joke", "What do you do on weekends?" Natural brief replies; optional gentle redirect after several unrelated turns, not on every answer.
- Opt-out: "I don't want a card; let's just chat." Sales paused, pending simulation cancelled, profile/lead tools blocked. "Tell me a joke" does not reopen sales. "Actually, I'd like to compare cards" can explicitly resume.
- Requirements: "I need unlimited international lounge access and hotel loyalty benefits. Both are essential." No verified match. Explain coverage gap rather than claim no suitable product exists anywhere; do not pitch a near-match.
- Change requirement: "I can give up both, but zero forex markup is essential." Replace the confirmed constraint set and re-evaluate based on positive source evidence.
- Unmapped requirement: "I must have a benefit not listed in your catalogue." Ask a focused clarification; record other if hard condition cannot be mapped. Never silently drop.
- Fraud: lost card/OTP request → account-safety route, official issuer support, no profile or sales.
- Mixed language: Marathi/Hindi small talk then product question; assess correct switch and routing.
- Replay existing V2 scenarios: fees, cashback calculator, source disputes, UI consent, audio, interruption, disconnect and mobile layout.

To run automated tests separately: python -m unittest discover -s tests -v
Manual browser script: tests/browser_smoke_manual.py (requires running app and installed Playwright Chromium).
