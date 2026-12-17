# LeadPilot

A small native macOS application that turns two real company websites into a source-backed B2B sales briefing. This is an independent interview prototype.

Seller and prospect researchers make independent OpenRouter calls in parallel. Their results feed an opportunity finder, an evidence auditor, a sales writer and a final reviewer, each with its own instructions and model call. Python checks the response shapes and source IDs. Claims reviewed, warnings, actual durations and source snapshots stay inspectable. Email is a draft; the app never sends it.

## Run on this Mac

Open `dist/LeadPilot.app`. It is a native arm64 bundle for macOS 14 or later, built and ad-hoc signed on this Mac. No Python installation is needed to run the bundle. It is not notarized for distribution to other Macs.

For a live analysis, open Settings, enter your OpenRouter key and test the selected model. Settings saves the key in a local owner-only `.env` file, loaded automatically on later launches. The tested default is `openai/gpt-4.1-mini`; availability and prices can change, and calls consume credits. Reports contain no key. Use Braintrust → Gamma for a rehearsed curated pair.

Select an agent in the left list, then use **Summary** or **Agent output**. Both tabs follow that agent: an extractive conclusion with expandable findings and evidence, and unchanged raw JSON. Live outputs appear as each agent completes. The dark workflow graph animates real running calls and stays stationary in saved replay; there is no animation checkbox. At smaller window heights the graph hides to keep the content readable.

Hover over any workflow node or agent-list entry for its inputs, tools and purpose. These architecture notes explain the shared requests/BeautifulSoup collector, separate OpenRouter calls and Python validation. They work before a run and during saved replay, without making additional calls. Agent-list entries also provide accessible descriptions and Shift+F1 help.

Choose **Load saved report** to open a genuine recorded run without a key or network. Reports and original website snapshots live under:

```text
~/Library/Application Support/LeadPilot/reports/
~/Library/Application Support/LeadPilot/cache/
```

Source development also reads this project's ignored `.env`. Copy `.env.example` to `.env` and put your key only in `.env`. The packaged app reads an optional `.env` in its Application Support directory instead; the project file is never bundled. Environment variables override files. Settings always works without either file.

## Develop and test

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python app.py
bash build_mac.sh
open dist/LeadPilot.app
```

Use native Apple Silicon Python 3.11 or 3.12. Pinned dependencies were installed and tested together on Python 3.12.13 / macOS 26.5.2 arm64. The build script runs the test suite before packaging and checks architecture and the bundle signature. Resources resolve from the bundle, and all runtime writes go outside it.

To open a particular recorded run directly:

```bash
open dist/LeadPilot.app --args --replay "/absolute/path/to/run.json"
```

## Files

| File | Responsibility |
| --- | --- |
| `app.py` | Qt window, background worker, activity signals, copy/export, source inspection and replay |
| `research.py` | Public URL validation, pinned public DNS connections, robots checks, bounded fetching and HTML parsing |
| `agents.py` | Six prompts/calls, parallel research, dependent stages, JSON validation and citation checks |
| `storage.py` | Atomic JSON, complete-report validation, credential rejection and safe HTML/Markdown rendering |
| `config.py` | Explicit `.env` location and environment/session settings |
| `presentation.py` | Extractive summaries and readable details from each actual agent output; no extra model calls |
| `ui_components.py` | Expandable stage views, status-driven animated graph and friendly pilot-bird mark |
| `style.qss` | Local system-font dark theme with blue and violet accents |
| `scripts/create_icon.py` | Render the pilot-bird mark as the Mac application icon |
| `tests/` | Deterministic unittest coverage; synthetic fixtures are tests only |
| `build_mac.sh` | Native arm64 PyInstaller bundle and verification |
| `DEMO.md` | Actual run results, checkpoint hashes and interview rehearsal |

## Collection and reliability

All eight directory companies passed a fresh check through the actual collector on December 17, 2026. Gamma, Perplexity and Canva homepages returned HTTP 403, so their root inputs use official developer documentation instead:

| Company | Research source |
| --- | --- |
| Gamma | https://developers.gamma.app/docs/getting-started |
| Perplexity | https://docs.perplexity.ai/ |
| Canva | https://www.canva.dev/docs/connect/ |

Braintrust, Langfuse, Modal, Unstructured and Notion use their homepages. Collection status and saved warnings disclose documentation coverage: platform/API capabilities, not a comprehensive company profile or proof of internal needs. Custom page paths are preserved. Unstructured's valid robots.txt is accepted despite its download MIME type; robots restrictions still apply. Sources and dates remain inspectable.

Before a demonstration, run `.venv/bin/python scripts/check_sources.py` to check all eight again with fresh requests and no model calls. It exits nonzero if any company lacks usable text. Website access can change after a successful check.

The collector requests a homepage plus up to two relevant same-domain pages. You can assign at most two extra official public URLs to either company. It retains at most about 12,000 characters per company, strips clutter and personal contact patterns, checks robots.txt, and limits bytes, redirects and network timeouts. Use sites whose terms permit this limited research. No logins, browser bypass, search API, mass crawl or private pages are involved.

Local/private addresses, userinfo and non-HTTP(S) URLs are rejected. Every redirect is revalidated. Website connections use a validated public IP while retaining the original TLS name, preventing DNS rebinding between validation and connection. Browser-only security pages are rejected as company evidence. For blocked or sparse sites, supply another official URL or actual pasted source text with its URL. Pasted material is visibly labeled **user-provided, not fetched**.

Cache reuse is opt-in and visibly records original fetch dates. Live mode always makes real model calls. Replay renders the actual six stored outputs without fake activity. A failed run never replaces the last completed report. HTTP 401/402/429, timeouts, provider failures, malformed JSON and unknown source IDs produce useful errors, with at most one retry for transient API failures.

Model review is fallible. A source ID establishes traceability, not factual entailment. Validate hypotheses in discovery and inspect the collected evidence. Saved reports are local records, not cryptographically authenticated artifacts. Public website text and reports are deliberately excluded from Git.

## Offline company matching and evidence audit

Click either website field for role-specific suggestions from eight curated AI/software companies, or filter by name/domain. Selecting either company opens only its two mapped counterparts; you choose the second company. Suggest match starts with Braintrust when both inputs are empty, then opens Gamma and Perplexity. An incompatible curated counterpart is cleared when a selection changes; custom URLs are preserved. Swap still exchanges the inputs for manual analysis. Matches are explicit prospecting hypotheses, not asserted purchasing needs or customer relationships. Recents only reorder eligible choices. Unknown public URLs remain usable manually. Typing and suggestions make no network/model calls. Only directory companies enter the local recent list. Directory domains and product capabilities were checked against public official pages; access during analysis still depends on robots and site availability.

The new evidence auditor runs after opportunities and before writing. It supplies verdicts with exact source quotations; Python rejects missing/invented evidence. Both writer and final reviewer receive the audit. An invalid audit gets one correction call against the same excerpts; a second invalid audit stops the run. This normally adds one model call, with a possible additional correction call, and can still fail; it is not a truth guarantee. New reports use schema 2 and contain six actual outputs; schema 1 reports retain their five recorded stages.

The packaged key lives at `~/Library/Application Support/LeadPilot/.env`, outside the bundle and Git. Environment values override local settings. The installer setup copies the existing project key only when the application key file is absent. Settings updates the local file with permissions 0600.

### Curated pairing map

| Seller | Potential customers |
| --- | --- |
| Braintrust | Gamma, Perplexity |
| Langfuse | Perplexity, Notion |
| Modal | Gamma, Canva |
| Unstructured | Notion, Canva |

Filtering works in reverse as well: choosing Canva offers Modal and Unstructured as sellers. Each row shows a short potential sales angle. Empty fields show four companies for that role; unknown URLs do not produce invented matches. Older directory entries in local recents are ignored.
