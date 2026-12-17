# Workflow explanation cards

Hover over any of the six workflow nodes or its label to see the stage's inputs, actual tools and purpose. The same text is available on agent-list entries, including accessible descriptions and Shift+F1 help. Cards explain the shared requests/BeautifulSoup collection step, separate OpenRouter calls, excerpt validation and draft checks, and distinguish live execution from recorded replay. They are static architecture notes and do not invoke a model.

Validation: all six node and label hit areas and sidebar explanations were exercised through Qt help events, with model requests blocked; no analysis started. The tooltip was visually inspected. All 38 tests passed. The keyboard-completion test now isolates recent-company history instead of depending on the user's local ordering.

---

# Accessible-source rehearsal

Fresh collection passed for all eight curated companies on December 17, 2026: Braintrust (3 pages), Langfuse (3), Modal (3), Unstructured (2), Gamma (1), Perplexity (1), Canva (1), and Notion (3). Run `.venv/bin/python scripts/check_sources.py` before presenting; no API key or model calls are needed for that check.

Gamma, Perplexity and Canva homepages returned HTTP 403. The app deliberately uses their official public developer documentation for root inputs, records the actual fetched URLs, and warns that this covers platform/API capabilities rather than the entire company or its internal needs. Custom page URLs remain unchanged. Unstructured's plain-text robots.txt was served as application/octet-stream; that specific MIME case is accepted while robots rules, public-address checks and response limits remain enforced.

A fresh Braintrust → Gamma analysis completed all six real agents with `openai/gpt-4.1-mini` at `2026-12-17T07:15:31+00:00`. Its genuine local report is `2026-12-17T07-15-31+00-00.json`, under Application Support/LeadPilot/reports. Stage durations: seller 4.59s, prospect 3.89s (parallel), opportunities 5.65s, auditor 18.58s, writer 4.88s, reviewer 16.66s.

Two Unstructured → Canva rehearsals stopped at invalid audit excerpt references, including one that exhausted a correction attempt; neither was saved as complete. An invalid audit now gets one correction attempt using the same excerpt catalog and explicit validation feedback. References and exact quotations must still pass validation; a second invalid result stops the run. This may add one paid call. The final accepted agent output remains unchanged raw JSON.

A subsequent fresh Unstructured → Canva run completed all six agents at `2026-12-17T07:20:20+00:00`, saved as `2026-12-17T07-20-20+00-00.json`. Its audit passed on the first call. Stage durations: seller 8.58s, prospect 2.42s (parallel), opportunities 6.30s, auditor 25.04s, writer 9.34s, reviewer 17.08s. Both new completed reports passed saved-report validation. Successful rehearsal does not guarantee future model outputs or website availability.

Current deterministic validation: 38 tests, including official-source routing and disclosure, original-input validation, robots MIME handling, and bounded audit correction. The native arm64 bundle was rebuilt, deep/strict signature verification passed, and its window was inspected while replaying the genuine Braintrust → Gamma report. Earlier release notes below are historical.

---

# Curated matching update

Current suggestions use eight companies and eight directional prospecting hypotheses: Braintrust → Gamma/Perplexity; Langfuse → Perplexity/Notion; Modal → Gamma/Canva; Unstructured → Notion/Canva. Choosing a seller opens exactly two prospects; choosing a prospect first offers exactly two sellers. Initial fields each show their four role-specific companies. There is no broad-tag fallback or unrelated recent-company injection.

Suggest match starts with Braintrust and opens its two choices without selecting a prospect or calling a model. Changing a recognized company clears an incompatible curated counterpart while preserving manually entered custom URLs. Swapping is retained for manual analysis and does not assert that reversing a pair creates another curated fit.

Validation: 34 tests pass, including the exact forward/reverse map, search and alias normalization, recent filtering, automatic opposite-field updates, stale-selection clearing, preservation of manual URLs, and keyboard selection through both dropdowns without starting analysis. Agents and saved-report formats are unchanged. No additional paid model rehearsal is needed for this offline-only matching change.

Earlier release notes follow for historical reference.

---

# Current software-focused workflow

The current app has two per-agent tabs: **Summary** (with expandable findings/evidence) and **Agent output**. The animation checkbox and Briefing tab have been removed. Animation automatically follows actual running work, and replay is stationary. A friendly lavender pilot bird with a mint folded wing is shared by the header and Mac icon.

Both website fields offer offline suggestions from 20 AI/software companies. Type a name/domain, select with arrows and Enter, use Swap, or choose Suggest match. Matching is many-to-many category relevance, not proof of purchasing needs. Custom public URLs remain supported. Suggestions never invoke a model or start analysis automatically.

The packaged app automatically loads its owner-only local `.env` in Application Support. Settings persists updates there. The key is excluded from the app bundle, reports, logs and Git.

The sixth agent is an evidence auditor between opportunities and writing. It selects numbered excerpts generated from the actual snapshots; Python resolves them to exact quotations and rejects unknown excerpt/source IDs. The writer and reviewer both receive the audit. Raw model verdicts/references are preserved. Earlier rehearsals with model-written quotations failed strict validation; no invalid run was saved as complete. Selecting exact excerpts resolved that failure mode. This establishes quotation traceability, not semantic correctness or a measured accuracy improvement.

Validation: 34 deterministic tests pass, covering matching, recents, keyboard URL selection, six-call dependencies, exact evidence validation, private key-file permissions and schema 1/2 report replay. Native UI controls and the two-tab layout were inspected. Old five-agent reports remain unchanged and replay without an invented auditor.

New genuine schema 2 live reports: Slack → Automattic, `2026-12-17T06-49-27+00-00.json` in Application Support/reports, with 18 audit checks. Model-stage durations: seller 13.67s, prospect 5.78s (parallel), opportunities 5.96s, auditor 25.43s, writer 7.53s, reviewer 24.49s. Cached snapshots retain their original collection dates and are visibly labeled.

PostHog → Linear also completed successfully: `2026-12-17T06-50-28+00-00.json`, with 16 audit checks. Both runs passed quotation/source validation and completed the writer and final reviewer. These are independent software-company research runs, not asserted customer relationships.

The historical rehearsal notes below describe earlier releases; use the current software-focused workflow above for the interview.

---

# Interview rehearsal

## Dark interface update

Select an agent, then choose **Summary**, **Briefing**, or **Agent output**. All three views stay scoped to the selected agent. Summary is a short extract from its actual output; Briefing has expandable sections for its complete findings; Agent output retains the original JSON. The reviewer includes the revised draft. Source links still open the actual collected snapshots.

The workflow graph shows the two parallel researchers joining the opportunity finder, writer and reviewer. Moving signals and node rings follow real running statuses only. Saved runs remain stationary; **Animate workflow** disables motion. The graph hides at compact window heights or while additional sources are expanded, preserving space for reading.

Update validation: 28 deterministic tests passed, including all three views following each of the five agent selections, unchanged JSON, safe expandable details, partial results, stationary replay and reduced motion. A further real Interface.ai → Ally analysis observed all five running stages, captured distinct animation frames during actual calls, and confirmed the animation timer stopped on completion. The Mac bundle was rebuilt with the new dark theme and flight-path application icon. Existing saved runs remain compatible.

## Ready on this Mac

Open `dist/LeadPilot.app`. Use **interface.ai → www.ally.com** for the live banking example. Regions.com returned a JavaScript security challenge during rehearsal, so it is not the demo prospect. The collector now rejects that challenge as insufficient company evidence.

The bundle is Apple Silicon arm64, built with Python 3.12.13 and PyInstaller 6.22.3 on macOS 26.5.2. Architecture and deep/strict ad-hoc signature verification passed. The app is local and not notarized; no installer, service or backend is needed.

## Genuine saved runs

These files are local, under `~/Library/Application Support/LeadPilot/reports/`, and are deliberately excluded from Git. They contain actual website snapshots and all five actual model outputs. All timestamps below are UTC (the evening of December 16 in Chicago).

| Pair | Recorded file | Sources | Reviewed claims |
| --- | --- | --- | --- |
| Interface.ai → Ally Financial | `2026-12-17T05-10-53+00-00.json` | 6 | 12 |
| Slack → Automattic | `2026-12-17T05-08-47+00-00.json` | 6 | 10 |

Both used `openai/gpt-4.1-mini` with real OpenRouter requests. The separate connection test also succeeded. None of the opportunity suggestions establish an actual purchasing need: the rehearsed opportunities were labeled **hypothesis to validate**.

| Pair | Seller | Prospect | Opportunities | Writer | Reviewer |
| --- | --- | --- | --- | --- | --- |
| Interface.ai → Ally | 4.91s | 8.63s | 5.87s | 3.59s | 17.78s |
| Slack → Automattic | 6.23s | 5.74s | 5.19s | 6.12s | 16.16s |

The first two durations overlap; they are independently timed parallel requests. Times exclude public-page collection. Future network/model times and outputs will vary.

## 60–90 second presentation

1. Enter `interface.ai` and `www.ally.com`. In Settings, supply the session key and test the model before the interview. Click **Analyze companies**.
2. Explain: “Two independently instructed agents research seller and prospect in parallel. Three more find possible matches, write a sales brief, and review factual claims against the collected sources.”
3. Show the actual activity states and durations. Open an agent output, then return to Briefing.
4. Scroll to an opportunity. Call out its hypothesis label. Click a source ID to show the exact collected text and original URL.
5. Show the discovery questions, pitch, email draft and claims reviewed. Explain a limitation or warning. Copy the draft; nothing is sent.
6. If network or credits fail, explicitly choose **Load saved report**, open the Ally run above and point to “Saved run — recorded on …; no live agent calls.” There is no simulated replay execution.

Suggested pitch: “I built a lightweight tool to automate sales preparation. Five specialized model calls interpret real company information, identify potential opportunities, prepare a briefing and review it against the sources. It gives a representative a starting point while making evidence and uncertainty inspectable.”

For Interface.ai, frame it as internal sales research. For Pareto Labs, emphasize the working desktop workflow, independent outputs, error handling and traceable evidence.

## Checks actually performed

- `python -m unittest discover -s tests -v`: 24 deterministic tests passed, including unsafe URLs/DNS/redirects (including multicast and IPv6 site-local addresses), response-size limits, robots denial, timeout/empty/challenge pages, stable source IDs, bounded pasted text, cache dates, parallel role dependencies, API retry/auth/JSON failures, citation checks, unsupported/uncited claims, credential rejection, complete-report validation and offline round trips.
- Qt event-loop test: a provider failure leaves Analyze disabled only while working, retains the previous complete report and restores controls afterward.
- Real source collection and five-call live analyses for both pairs above; no fixtures or fabricated fallback reports used.
- A further native UI live run of Interface.ai → Ally completed at `2026-12-17T05:17:09+00:00`, saving another genuine run. The Analyze button remained disabled during execution and 193 Qt timer callbacks continued while the network work ran. One earlier rehearsal was interrupted by the concurrent Wi-Fi-off test; it surfaced a collection timeout and was rerun successfully after connectivity was restored.
- Native Qt controls exercised: saved-run loading, all five output selections, copy, JSON export/reopen, Markdown export, source-inspection dialog and long-report scrolling. Exported data matched the original outputs.
- Native window screenshots inspected at 1150×760 and 840×620. The expanded source form uses scrolling to preserve readable controls. Light styling remains readable with the Mac in dark mode.
- `bash build_mac.sh` succeeded; `file` reported `Mach-O 64-bit executable arm64`; `codesign --verify --deep --strict` passed.
- Actual packaged app launched through macOS LaunchServices using `--replay` and the real Ally report while Wi-Fi (`en0`) was **Off**. Its native window visibly rendered the recorded report, citations and actual agent durations with no API key. Wi-Fi was restored to **On** afterward. A separate bundle process also stayed running with all network operations denied and working directory `/`.
- VS Code remained open for this build session. The bundle was launched independently through LaunchServices, but a literal Finder double-click with the editor closed remains a useful final rehearsal before screen sharing.

Do not show `.env` or the editor's credential tab during screen sharing. The app's Settings key field is masked. Reports, cache, screenshots, build output and `.env` stay local.

## GitHub checkpoints

Public repository: https://github.com/Sridharmalladi/LeadPilot

| Step | Commit | Checks at checkpoint |
| --- | --- | --- |
| 1 · Desktop shell | `2bf244a29ad26de5f3a774146cf31d1c1400583b` | 2 tests passed; remote HEAD matched |
| 2 · Public website collection | `d4a4d18546968172000a8bd280028f2841929240` | 9 tests passed; real Interface.ai pages fetched; remote HEAD matched |
| 3 · Five agents | `a684a6c541fb8e57ce2a7a0ffaa2af1ecc731eb9` | 15 tests passed; remote HEAD matched; real model connection tested |
| 4 · Reports and replay | `4e593436e41ea7ae50750cee2528f86b07129fbe` | 20 tests passed; remote HEAD matched |
| 5 · Packaging and rehearsal | Current final commit (`git rev-parse HEAD`) | 24 tests, two real pairs, native build, control checks and packaged offline replay |

The handoff message includes the final step's commit. No force pushes were used. Before each checkpoint, intended files were inspected and staged explicitly. Reachable Git history was checked for OpenRouter credential patterns; no key is published.
