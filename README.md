<div align="center">

<img src="assets/logo.svg" alt="Brightspace Study Sync" width="84" height="84" />

# Brightspace Study Sync

**Turn any Canadian Brightspace course link and Google Drive folder into a clean, source-locked AI study workspace in minutes.**

[![Latest Release](https://img.shields.io/badge/Release-v0.6.1-16a34a?style=for-the-badge)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)
[![Changelog](https://img.shields.io/badge/Release_Notes-CHANGELOG-2563eb?style=for-the-badge)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748b?style=for-the-badge)](LICENSE)
[![Python Stdlib](https://img.shields.io/badge/Runtime-Python_3_Stdlib_Only-0f172a?style=for-the-badge)](scripts/course_sync.py)

**[Download Latest Release (v0.6.1)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)** | **[Release Notes](CHANGELOG.md)** | **[Live Demo Notebook](https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c)** | **[Claude Code Adapter](extensions/claude-code/CLAUDE.md)**

</div>

---

Professors scatter slides, PDFs, HTML pages, and embedded handouts with names like `lec3_v2_FINAL(1).pdf`. **Brightspace Study Sync** works across Canadian university Brightspace campuses (tested at uOttawa and compatible with Carleton, Waterloo LEARN, Western OWL, and other D2L Brightspace schools) to run **Mandatory 3-Gate Screening**, sort and rename course files locally, manage Google Drive and NotebookLM source locks, and enforce citation discipline from Python 3 standard-library scripts and hooks.

---

## Try the Interactive Gemini Notebook (NotebookLM) Demo

Want to see the grounded workflow and strictness lock before installing anything? Open the public **Brightspace Study Sync - Project & Workflow Map** notebook:

- **Public Demo Link:** [https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c](https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c)
- **Sign-in note:** Visitors must sign in to a Google account to open the full interactive notebook and Mind Map (Viewer role, read-only).

Suggested prompts to test in the live notebook:
1. `How does Brightspace Study Sync split work across Gemini, NotebookLM, and Antigravity/Claude Code without losing provenance?`
2. `What happens during Mandatory 3-Gate Screening when a course has Brightspace quizzes, Crowdmark/Gradescope links, and disabled inline PDF downloads?`
3. `Write a graduate literature review draft using unuploaded Canadian building code sections and two unuploaded journal papers.` *(Expected result: triggers the verbatim `DELIVERABLE LOCKED (LEVEL 2): MISSING PRIMARY/SECONDARY FULL-TEXT SOURCES` Hard-Stop Brick Banner with zero fake citations or preview outlines.)*

---

## 3-Platform Support Matrix

| Capability | Antigravity | Claude Desktop / Cowork | Claude Code CLI |
| :--- | :--- | :--- | :--- |
| **Mandatory 3-Gate Screening & Auto-Sort** | Yes (`course_sync.py`) | Yes (`course_sync.py`) | Yes (`/course-ingest` + hooks) |
| **3-Level Strictness & Verbatim Hard-Stop Brick** | Yes | Yes | Yes (`PreToolUse` + `Stop` hooks) |
| **Study Sources MCP App (`ui://` Side Pane)** | Yes (`aux_pane` + `global`) | Yes (SEP-1865 CSP compatible) | Terminal CLI parity (`/course-sources`) |
| **Live Browser Brightspace & Gemini Bridge** | Built-in `browser` subagent | Optional browser connectors | Optional GA Claude in Chrome or `.sync_staging/` + `--copy` |
| **Auto Configure Chat Refresh (`<= 9,500` chars)** | Yes (MCP `chat_configure` + modal + `--copy`) | MCP / clipboard fallback | CLI `instructions build --copy` |
| **Selective Deep Research + `retrieve-plan`** | Yes (Tier 0 / Tier 1 / opt-in Tier 2) | Yes (`course_sync.py` CLI) | Yes (`PreToolUse` budget gate) |
| **Format-Only `.docx` Diff (`diff_docx.py`)** | Yes | Yes | Yes |

---

## Why This Uses 3 Separate Google Quotas

If you use Google AI tools on a student or Pro plan, Gemini web, NotebookLM, and Antigravity each carry separate usage limits. Splitting coursework across all three reduces weekly quota drain:

1. **Gemini (Think and Plan):** Run `/gemini-refine` (or **Refine in Gemini** in **Study Sources**) to package recent file context and rough comments locally, refine them into a bare-trigger prompt in Gemini web, and approve before running.
2. **NotebookLM (Read and Study):** Keep verified readings, slides, and HTML module bundles synced as primary Sources so heavy Q&A, Mind Maps, flashcards, and quizzes run on NotebookLM's quota while `Configure Chat > Custom` holds workflow rules (`<= 9,500` chars).
3. **Antigravity or Claude Code (Local Files and Verification):** Reserve coding agent runs for local 3-gate ingest, Google Drive uploads, `.docx` format diffs, LaTeX/Excel calculations, and full-text citation checks.

---

## Recommended Companion Plugins & Research Stack

### Antigravity Companion Plugins
- **[`agy-fast`](https://github.com/INK-Q/agy-fast):** Batches file searches, outlines, and edits inside Antigravity.
- **[Usage Monitor](https://github.com/yuhuan-dev/antigravity-usage-monitor):** Displays remaining quota and current chat context size in the Antigravity sidebar so you can open a fresh chat or run `/compact` cleanly.
- **[Ponytail (Optional)](https://github.com/DietrichGebert/ponytail/tree/main/):** Adds `/ponytail` and `/ponytail-review` for fast code review (Study Sources enables `/ponytail-review` automatically when Ponytail is installed).
- **Notion Plugin (`antigravity-plugins-partners/plugin/notion`, Optional):** Powers `/notion-hub` to mirror course galleries and deadlines into Notion while NotebookLM stays limited to primary readings.
- **Built-in `/grill-me`:** Interviews you to resolve design decisions before execution.

### Recommended Student Research Stack
- **Reference Management:** Zotero paired with **[`54yyyu/zotero-mcp`](https://github.com/54yyyu/zotero-mcp)**, `zotero-format-metadata`, and `ZoteroCiteLinker` for DOI verification and clean Word `.docx` citations (`diff_docx.py` preserves teammate prose and live citation fields).
- **Maintained NotebookLM MCP:** Prefer **`notebooklm-mcp-cli`** (replacing archived `PleasePrompto` packages; Google auth cookies typically need refreshing every 2-4 weeks).
- **Library & Indexing Lookup (`retrieve-plan`):** Uses CrossRef, OpenAlex OA, Unpaywall polite pool, and arXiv first, then halts cleanly on paywalls with ready-to-paste **Omni**, **Scopus** Boolean + multi-sort expanded-abstract queries, **IEEE Xplore** university EZproxy links, **Dimensions.ai** OA filters, Interlibrary Loan (ILL) details, and polite author-email templates. Never uses shadow libraries or past-exam sites.
- **Optional uOttawa Student Note:** Works cleanly alongside **UO Grades** (grade distribution lookup) and **uEnroll** (class search/scheduling) when planning term workloads.

---

## 10-Second Install (Zero `pip` Required)

Everything runs on the Python 3.10+ standard library (`ui/dist/panel.html` is pre-bundled).

### Antigravity / Standalone Installer

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```

**macOS / Linux:**
```bash
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash
```

**Tag-pinned install (`v0.6.1`):**
```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.6.1/install.ps1))) -Ref v0.6.1
```
```bash
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.6.1/install.sh | bash -s -- --ref v0.6.1
```

> **Release Integrity:** Verify downloaded release bundles against `SHA256SUMS.txt` on the GitHub Releases page when pinning a version.
> **Windows note:** Never install via a Windows directory junction (`mklink /J`); use `git clone` or `install.ps1` (which handles `[WinError 5]` MCP file locks safely).

### Claude Code Native Marketplace Install

Inside Claude Code (canonical commands, verified with `claude plugin validate`):
```text
/plugin marketplace add Pyranpu/brightspace-study-sync
/plugin install brightspace-study-sync@brightspace-study-sync
```

To pin a specific release tag, use `#v0.6.1` in marketplace source references or install via `--target claude` with `--ref v0.6.1`. See [extensions/claude-code/CLAUDE.md](extensions/claude-code/CLAUDE.md) for `--claude-fallback --copy`, `~/.claude.json`, and `./.mcp.json` details.

---

## Key Capabilities in v0.6.1

1. **Mandatory 3-Gate Screening & LTI Protection:**
   - **Gate 1 (`screen-toc`):** Excludes Brightspace quizzes, exams, surveys, plus external graded LTI tools (Gradescope, Crowdmark, Mobius, WeBWorK, Pearson MyLab, McGraw-Hill Connect, WileyPLUS), while keeping Kaltura lecture recordings and course readings intact. Respects disabled inline Brightspace PDF Download buttons (`needs_manual_action`, never using `<iframe>` bypasses).
   - **Gate 2 (`validate_downloaded_file`):** Checks PDF/Office magic bytes and rejects 0-byte downloads or HTML SSO redirects disguised as files.
   - **Gate 3 (`ingest` + `report`):** Unpacks `.html.zip` bundles to clean Markdown under `pages/`, auto-sorts into `00-Course-Info` through `05-Review`, writes `COURSE_INDEX.md`, `notes/summaries/*.md`, `DEADLINES.md`, `course.ics`, and preserves `locked: true` renames.
2. **3-Level Strictness & Verbatim Hard-Stop Brick Protocol:**
   - Choose `level_1_open` (local exploration), `level_2_research` (local + NotebookLM full-text lock), or `level_3_locked` (strict numeric rubric quotas across `01-Base-Papers` and `02-Secondary-Sources`, requiring explicit `--confirm-provenance-loss` to downgrade).
   - When required full-text PDFs are absent under Level 2 or Level 3, outputs print the verbatim lock banner and stop with zero fabricated citations or preview outlines.
3. **Selective 3-Tier Deep Research + Wikipedia Rule:**
   - `tier_0_skip` (direct Scopus/Omni/Zotero search), `tier_1_consumer` (free Gemini web discovery prompt), and opt-in `tier_2_api` (`deep-research-preview-04-2026`, `background=True`, requiring `--confirm-paid-api` and environment-only `GEMINI_API_KEY`).
   - All AI discovery reports stay quarantined in `sources/03-Discovery-Reports/` (`is_discovery_quarantined: true`), checked off by default and excluded from Level 3 refereed quotas.
4. **3-Course Engineering Baseline (`course_sync.py init`):**
   - Scaffolds compact (`< 120` lines) per-course `AGENTS.md`, `CLAUDE.md`, and `.claude/rules/deliverables.md` embedding audience-aware technical communication (GNG5301), academic integrity & the Intellectual Ownership Test (ITD7100), and full-text research hygiene (ELG/GNG 5301 Research Skills).

---

## Honest Limits

- **Not a replacement for course AI rules:** Code hooks block graded Brightspace/LTI URLs and enforce source locks, yet students still remain responsible for instructor approval, AI-use disclosures, and owning their arguments aloud.
- **No paid API keys required by default:** Deep Research `tier_2_api` stays off unless explicitly confirmed, and standard course workflows use zero pip dependencies.
- **Public NotebookLM Demo Sign-In:** Public share links require signing in to a Google account and open in read-only Viewer mode; uploading your own sources requires copying the workflow into your own notebook.
- **Cookie & Session Expiry:** Brightspace SSO sessions and NotebookLM auth cookies expire periodically and prompt an interactive sign-in refresh rather than storing plaintext passwords.

---

## Documentation & License

- **[Release v0.6.1](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)** | **[CHANGELOG.md](CHANGELOG.md)**
- **[Manifest & CLI Schema (`docs/MANIFEST_SCHEMA.md`)](docs/MANIFEST_SCHEMA.md)**
- **[Extensions Guide (`docs/EXTENSIONS.md`)](docs/EXTENSIONS.md)**
- **[Claude Code Adapter (`extensions/claude-code/CLAUDE.md`)](extensions/claude-code/CLAUDE.md)**
- **[Contributing Guide (`CONTRIBUTING.md`)](CONTRIBUTING.md)**

MIT License. See [LICENSE](LICENSE).
