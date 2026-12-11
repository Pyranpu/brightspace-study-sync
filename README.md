<div align="center">

<img src="assets/logo.svg" alt="Brightspace Study Sync" width="84" height="84" />

# Brightspace Study Sync

![Page views](https://pyranpu-page-counter.netlify.app/.netlify/functions/pageviews?repo=brightspace-study-sync)

**A plugin with a guided walkthrough into using AI agents for school, turning any Brightspace course or similar School website into a verified, source-locked study workspace.**

[![Latest Release](https://img.shields.io/badge/Release-v0.6.1-16a34a?style=for-the-badge)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)
[![Changelog](https://img.shields.io/badge/Release_Notes-CHANGELOG-2563eb?style=for-the-badge)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748b?style=for-the-badge)](LICENSE)
[![Python Stdlib](https://img.shields.io/badge/Runtime-Python_3_Stdlib_Only-0f172a?style=for-the-badge)](scripts/course_sync.py)

**[Download Latest (v0.6.1)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)** | **[Release Notes](CHANGELOG.md)** | **[Claude Code Guide](extensions/claude-code/CLAUDE.md)**

</div>

---

## Why I Built This

Every prof repeats the same thing: be certain of your AI usage and where your info actually came from. Too many students use AI blindly and say they checked it, missing how much deeper their understanding and how much better their work could be when it stays tied to real readings.

I built **Brightspace Study Sync** as a free plugin (Antigravity / Claude Code) and step-by-step intro to using AI agents for school. Give it a Brightspace link to save slides and PDFs locally on your PC, sync to Google Drive, and load into NotebookLM for verified, draft-to-submission study. It works at uOttawa and across Canadian universities running Brightspace (uOttawa, Carleton, Waterloo LEARN, Western OWL, and others).

## Try It First (No Install Needed)

Want to see how a synced, source-locked workspace behaves before installing anything? Open the public read-only demo notebook:

* **Live Demo Notebook:** [Brightspace Study Sync - Project & Workflow Map](https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c)

* **Note:** Google asks you to sign in to view the interactive notebook and Mind Map (read-only Viewer mode).

**Try asking the demo notebook:**

1. `How do NotebookLM, Gemini Web, and Antigravity/Claude Code work together without losing track of my sources?`

2. `What happens when a Brightspace course has graded quizzes, Crowdmark links, or PDFs with downloads disabled?`

3. `Write a graduate literature review using unuploaded Canadian building code sections and two unuploaded papers.` *(Watch it trigger the strict lock banner and block drafting until full-text primary and secondary sources are in your workspace.)*

## Quick Install (Start Here)

Everything runs on Python 3.10+ using the built-in standard library (no `pip` installs or extra Python packages required). Follow these 5 steps for **Antigravity**, or jump down to **Using Claude Code Instead?** at the bottom if you are starting in **Claude Code**.

### Antigravity (Recommended)

1. **Get the Student Plan:** Sign up for the student [Google AI Pro Plan](https://gemini.google/students/) (the middle plan, around $6/month for students) so you can use Antigravity with higher Gemini and NotebookLM limits.

2. **Install Antigravity:** Download and install the [Antigravity](https://antigravity.google/) desktop app.

3. **Install the Plugin:** Open your terminal and paste the command for your computer.

   * **Windows:** Open **PowerShell** (press the Windows key, search `PowerShell`, and open it; do not use Command Prompt) and paste:

     ```
     irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
     
     ```

     *(If you accidentally opened Command Prompt instead, run `powershell -c "irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex"`.)*

   * **macOS / Linux:** Open **Terminal** and paste:

     ```
     curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash
     
     ```

4. **Open Antigravity:** Sign in with your Google account. For initial setup, set your model to **Orchestrator (Gemini 4 Neon Low)** to protect your weekly quota.

5. **Create Your Workspace and Run `/setup`:** Create a local folder on your PC for your school files and open it as a new project in Antigravity (or just start in a blank window), then type `/setup` in the chat. The plugin will walk you through the rest.

## What This Actually Does (In Plain English)

If you have never used these AI tools before, here is the simple version:

You paste your **Brightspace course link** once. The plugin downloads all your lecture slides and readings onto your PC, organizes them into clean folders, backs them up to Google Drive, and loads everything into a private **Google NotebookLM** for that course.

From there, you have an AI tutor that **can only pull answers from your prof's actual files** (never random websites). Every answer comes with clickable numbers that jump straight to the exact slide or page and highlight it so you can double-check it yourself.

## Wait, What Are the 3 Tools? (And Why Use All 3?)

Most students try to cram everything into one normal AI chat and either hit limits or get made-up info. This setup uses three free/student tools where each one has one clear job:

1. **NotebookLM (Your Course-Only AI Binder):** Think of this as a private search engine and study binder built strictly from your uploaded Brightspace PDFs. It cannot pull random info from the web. Every answer links straight to the highlighted quote in your prof's slides, and it can turn your readings into study guides, flashcards, mind maps, and podcast-style audio summaries.
2. 
3. **Gemini (Your Normal AI Chat, Connected to Your Course):** Google's main AI chat (similar to ChatGPT), except you can attach your NotebookLM course binder to it. Use it to brainstorm ideas, double-check draft flashcards or study sheets against your readings, and save your own writing and slide style so your work sounds like you.
4. 
5. **Antigravity (The Helper App on Your PC):** Unlike a web chat that only gives you text to copy-paste, Antigravity lives on your computer and actually handles your files. It downloads and organizes your Brightspace course, builds real Word (`.docx`) and PowerPoint (`.pptx`) files on your PC with your citations and speaker notes, and pushes flashcards into Anki. You can even leave your PC on at home and tell it what to do from your phone browser.

## What You Get in `v0.6.1`

* **Hands-Off Brightspace Syncing:** Saves course slides, readings, and HTML pages locally on your PC, syncs to Google Drive, builds a course index and deadline calendar (`course.ics`), and skips graded quizzes, exams, and external LTI portals (Gradescope, Crowdmark, Mobius, WeBWorK, MyLab, Connect, WileyPLUS).

* **Academic Integrity & 3 Strictness Levels Built Into the Study Panel:** Built around three uOttawa reference sources (*ELG/GNG5301 - Professional Skills and Responsibility*, *GNG 5301 - Research Skills for Engineers*, and *ITD7100 - Responsible Conduct of Research*), with three strictness levels directly inside the Study Panel:

  * **Level 1 (Open Study):** Open study and exploration from your course materials.

  * **Level 2 (Research with Secondary Source Tracking):** Research with secondary source tracking and full-text source checks.

  * **Level 3 (Locked Workspace):** Locks deliverables and blocks drafting until full-text primary and secondary sources are in your workspace.

* **Your Style, Zero AI Artifacts:** Build a writing and slide style globally or per course, then generate Zotero-synced Word (`.docx`) files and PowerPoint decks with clean animations and speaker scripts matched to your voice under anti-AI formatting rules.

* **Updated Study Panel (`v0.6.1`):** Shows clear Google Drive connection badges (`Drive Connected`, `Drive Offline`, `Drive Syncing...`) with one-click reconnect, and automatically detects when you clear stale NotebookLM chat history after updating sources.

## Coming Soon (Roadmap)

Updates are shipping in focused weekly releases across both **Antigravity** and **Claude Code** so every version stays stable and easy to use.

### Next Up (`v0.6.x`): Anki + Onigiri Integration, One-Command `/setupfull` & Automated Paper Pipeline

* **Full Anki + Onigiri Flashcard Pipeline:** Export and push source-checked flashcard decks directly into Anki (styled cleanly for the external **Onigiri** add-on in light and dark themes) while keeping FSRS spaced repetition intact on re-imports. Active strictness rules carry over automatically, including stripping outside explanations under Level 3.

* **Shared Gemini-to-Antigravity Context Handoff:** Keep prompt tuning and refinement inside Gemini Web with your NotebookLM notebook linked, then hand verified CSVs, prompts, and context cleanly back to Antigravity or Claude Code without extra copy-paste friction.

* **One-Command Full Setup (`/setupfull`, Orchestrator Neon High):** Modular setup split into three standalone subsections you can run all at once or individually anytime:

  * **`/setupfull plugins`:** Checks, installs, repairs, and updates your chosen stack (`agy-fast` with automatic turn-1 hook fix, `Usage Monitor`, `Ponytail`, `Atom`, Anki + Onigiri/AnkiConnect, Zotero + Linter + Better BibTeX, NotebookLM Tools, `Sci-Hub-Chrome-Extension`, and uBlock links).

  * **`/setupfull course`:** Verifies Google Drive and NotebookLM auth, creates your course Drive folder and NotebookLM notebook, links your Brightspace URL, and runs the initial sync.

  * **`/setupfull paper`:** End-to-end literature workflow. Builds your Advanced Scopus query in Gemini, screens your exported top-20 Scopus abstracts PDF in Gemini, automatically fetches the selected full-text PDFs through Sci-Hub / Anna's Archive (verified with Gate 2 PDF checks), and organizes every verified paper locally, in Google Drive, and straight into your NotebookLM notebook.

### Following (`v0.7.x`): Linked-Notebook Refinement, Targeted Citation Repair & Local Figure Extraction

* **Gemini + Linked NotebookLM Refinement Loop:** Ready-to-use review packets for auditing NotebookLM flashcards, custom reports, and chat instructions against your linked course sources inside Gemini.

* **Study Panel Drop-Zone & Targeted Citation Repair:** Drop an exported NotebookLM study guide into the Study Panel (or a watched folder) to fill missing slide anchors with a focused Gemini check on only the missing spots, leaving verified prose untouched.

* **Local Slide Figure Extraction & Clean Report Compiler:** Extract diagrams and photos directly from course PDFs (including 2-up lecture handouts), fix messy tables and equations into native editable Word math, and build clean cheatsheets compatible with Anki's Paper add-on.

* **Live Zotero Citation Sync:** Connect to local Zotero for live, refreshable Word citations alongside source-lock audit checks.

### Planned (`v0.8.0`): Automatic uOttawa AI Disclosure Logs & Optional Notion Hub

* **Auto-Saved Methodology Logs & AI Disclosure Export:** Automatically saves a project methodology log in your course folder (no prompting) to track design decisions, active sources, and tools used, paired with quick formatting aligned to uOttawa librarian AI disclosure guidelines.

* **Optional Notion Course Hub:** Mirror your course folders and deadline list into an optional Notion workspace so Notion handles visual course organization while NotebookLM holds your active readings.

## Recommended Stack & Companion Tools (Replicate My Full Setup)

You can start using Brightspace Study Sync on its own, or run **`/setupfull`** *(coming in `v0.6.4`)* to check, install, repair, and update the full stack I use every day. Every tool below is free or open-source and handles a specific part of the study and research workflow.

### 1. Antigravity Plugins (Speed, Quota Control & Code Discipline)

* [**agy-fast**](https://github.com/INK-Q/agy-fast)**:** Makes everything much more efficient.. saves weekly quota.

* [**Usage Monitor**](https://github.com/yuhuan-dev/antigravity-usage-monitor)**:** Watch what it is doing! Every little thing! Live sidebar and status bar tracker for your 5-hour and weekly quota pools, reset timers, and chat context size. Run `/compact` or switch to a new chat when you see your main get 80% full!

* [**Ponytail**](https://github.com/DietrichGebert/ponytail/tree/main/)**:** Basically just makes everything neat and clean without bloat. Keeps generated scripts lean and should be run to catch bugs before generating anything with `/ponytail-review`.

* [**Atom **](https://github.com/Arnav8452/atom)***(Optional)*****:** Lightweight pixel mascot for Antigravity that dresses up in little outfits depending on the model you choose, spawns little subagent minions while it runs to show you what it is doing, and sleeps (`Zzz`) when it is not busy. He is cute :3

### 2. Study, Flashcards & Gemini Across Devices

* **Anki + Onigiri (`1011095603`) + AnkiConnect (`2055492159`):** Primary flashcard destination for spaced repetition (FSRS) with a modern dashboard and dark/light theme support.

* **Gemini Apps ([Windows](https://gemini.google/download/windows/) | [Android](https://play.google.com/store/apps/details?id=com.google.android.apps.bard) | [iOS](https://apps.apple.com/app/google-gemini/id6477489729)):** Keep brainstorming, prompt tuning, linked-NotebookLM refinement, and paper screening inside Gemini so you save your Antigravity quota for local file builds.

### 3. Literature Search, Full-Text Retrieval & Citations

* [**Scopus**](https://www.scopus.com/pages/home#basic)**:** Run structured Advanced Boolean queries drafted in Gemini, have it grab the top 20 abstracts found based on what you want to write a paper about, sort by date and citation count, export the top 20 as a PDF for fast screening, and respond back with what it found based on what you want to write about. With this plugin, these sources found can be automatically downloaded with the plugin and extensions below V

* [**Sci-Hub**](https://sci-hub.ru/) **& [Anna's Archive](https://annas-archive.gd/):** Pull full-text journal articles and textbooks straight by DOI or title COMPLETELY. FREE. FULLTEXT PDFs. Full papers instead of abstracts renamed and sorted automatically into your local drive for when you are writing a paper with this plugin.

* [**Sci-Hub Chrome Extension**](https://github.com/txapotxapa/Sci-Hub-Chrome-Extension)**:** Open-source browser extension for one-click DOI lookups while browsing Scopus or publisher pages.

* [**Zotero Desktop**](https://www.zotero.org/download/) **+ [Zotero Connector](https://chromewebstore.google.com/detail/zotero-connector/ekhagklcjbdpajgpjgmbionohlpdbjgc):** Captures papers in one click from your browser and syncs live, verified citations straight into Word (`.docx`) deliverables.

* [**Linter for Zotero (`zotero-format-metadata`)**](https://github.com/northword/zotero-format-metadata)**:** Zotero add-on (`.xpi`) that catches duplicates on import, fixes title casing and subscripts/superscripts, fills ISO 4 journal abbreviations, and updates missing DOI metadata in one click.

* [**Better BibTeX for Zotero**](https://zoteroplugins.org/p/zotero-better-bibtex)**:** Zotero add-on (`.xpi`, Zotero 8-10+) that generates stable citation keys and auto-exports a live `.bib` or CSL JSON file whenever your collection changes so Gemini and Antigravity always stay synced.

### 4. Browser Power Tools & Protection

* [**NotebookLM Tools for Gemini Notebook**](https://chromewebstore.google.com/detail/notebooklm-tools-for-gemi/hiibkpjljigehlnnecbgehkhfibmahjn)**:** Adds a live Gemini Notebook quota meter, saved `/prompt` shortcodes, synced collections, source folders, and one-click chat/Studio exports right inside NotebookLM.

* **Ad & Redirect Blocker ([uBlock Origin Lite for Chrome](https://chromewebstore.google.com/detail/ublock-origin-lite/ddkjiahejlhfcafbddmgiahcphecmpfh) | [uBlock Origin for Edge](https://microsoftedge.microsoft.com/addons/detail/ublock-origin/odfafepnkmbhccpbejgmiehpchacaeak)):** Blocks pop-ups, trackers, and deceptive download buttons across research portals and mirror sites.

### Using Claude Code or Claude Desktop Instead? (Compatibility, Install &amp; Roadmap)

Brightspace Study Sync runs as a native **Claude Code** plugin and shares the exact same local Python 3.10+ backend as Antigravity. Your course folders, Google Drive sync, strictness locks, and study files work across both tools, so you can start in Claude Code and move to Antigravity later without redoing your setup.

* **What works natively in Claude Code today (`v0.6.1`):** Full 3-step Brightspace screening and folder organization, deadline calendar generation (`course.ics`), all 3 academic integrity strictness levels enforced automatically by built-in Claude hooks (skipping graded portals, blocking missing-source drafts, and guarding against unconfirmed paid API calls), Zotero citation checks, Word `.docx` formatting checks, and NotebookLM chat instruction updates.
* **Where Antigravity differs:** Antigravity adds a built-in browser agent for hands-off Brightspace navigation, a docked visual Study Panel with live Google Drive status badges, and remote prompting from a phone browser tab. In **Claude Code CLI**, you get full terminal command parity (`/course-init`, `/course-ingest`, `/course-sources`, `/course-qa`) plus clipboard fallbacks. **Claude Desktop** also supports the visual Study Sources side pane.

### Install in Claude Code

Run these two commands inside an active `claude` session:

```text
/plugin marketplace add Pyranpu/brightspace-study-sync
/plugin install brightspace-study-sync@brightspace-study-sync
```

Then run `/setup` (or `/course-init`) to get started. See the [Claude Code Guide](extensions/claude-code/CLAUDE.md) for standalone installer flags (`--target claude`), tag pinning (`#v0.6.1`), hooks, and MCP options (`~/.claude.json` or `./.mcp.json`).

### Feature Parity at a Glance

| Capability | Antigravity | Claude Desktop | Claude Code CLI |
| :--- | :--- | :--- | :--- |
| **3-Step Brightspace Sync & Auto-Sort** | Yes | Yes | Yes (`/course-ingest` + hooks) |
| **3 Strictness Levels & Source Lock** | Yes | Yes | Yes (automatic blocking hooks) |
| **Visual Study Sources Panel** | Yes (full Study Panel) | Yes (side pane) | Terminal commands (`/course-sources`) |
| **Brightspace & Gemini Browser Handoff** | Built-in browser agent | Optional browser connectors | Optional Chrome connector or clipboard fallback |
| **NotebookLM Chat Rule Refresh** | One-click update | MCP or clipboard copy | CLI build + clipboard copy |
| **Free-First Research & Quarantined AI Notes** | Yes | Yes | Yes (hook budget guard) |
| **Word `.docx` Format Verification** | Yes | Yes | Yes |

### What Is Planned for Claude on the Roadmap

Every major milestone ships with shared backend and Claude Code parity so terminal users are never left behind:

* **`v0.6.x` (Anki + Onigiri, Modular Setup & Paper Pipeline):** Full CLI flashcard linting, strictness-aware export (with Claude hooks verifying Level 3 decks strip outside explanations), and direct AnkiConnect pushing (`127.0.0.1:8765`) with zero extra MCP context overhead. Also adds shared Gemini handoff folders, CLI support for the Scopus-to-Sci-Hub/Anna's Archive paper ingestion pipeline, and lightweight skill-first Zotero and NotebookLM setups (pairing well with **Ponytail 5** in Claude Code).
* **`v0.7.x` (Refinement Packets, Citation Repair & Local Report Compiler):** Full CLI parity for generating linked-NotebookLM review packets, running local PDF slide figure extraction, and compiling clean Word (`.docx`) study guides with native editable math and live Zotero citations.
* **`v0.8.0` (Auto-Saved uOttawa AI Disclosure Logs & Optional Notion Hub):** Automatic methodology logging wired directly into Claude Code's session and tool hooks (no extra prompting), one-command uOttawa librarian AI disclosure exports, and optional Notion course hub syncing through Notion's official remote MCP (`https://mcp.notion.com/mcp`).

</details>

<details>
<summary><strong>Advanced: Pin a Specific Release (v0.6.1), Release Integrity &amp; Windows Notes</strong></summary>

**Pin to `v0.6.1` (Windows PowerShell):**

```powershell
& ([scriptblock]::Create((irm [https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.6.1/install.ps1](https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.6.1/install.ps1)))) -Ref v0.6.1
```

**Pin to `v0.6.1` (macOS / Linux):**

```bash
curl -fsSL [https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.6.1/install.sh](https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.6.1/install.sh) | bash -s -- --ref v0.6.1
```

* **Release Integrity:** Verify downloaded release bundles against `SHA256SUMS.txt` on the GitHub Releases page when pinning a version.
* **Windows Note:** Do not install via a Windows directory junction (`mklink /J`). Use `git clone` or `install.ps1`, which handles `[WinError 5]` MCP file locks safely.
* **Claude Code Tag Pinning:** Append `#v0.6.1` or use `--target claude --ref v0.6.1`. See [extensions/claude-code/CLAUDE.md](extensions/claude-code/CLAUDE.md) for `--claude-fallback --copy`, `~/.claude.json`, and `./.mcp.json` options.

<details>
<summary><strong>How It Keeps Your Work Safe (Under the Hood)</strong></summary>

1. **3-Step Sync Checks & Graded Work Protection:**

   * **Skips graded pages:** Leaves out Brightspace quizzes, exams, surveys, and external grading portals while still grabbing your lecture recordings and course readings. If a prof disables downloading on a PDF, the plugin respects that and flags it for you.

   * **Catches broken downloads:** Checks every saved file to block blank downloads or Brightspace login pages from getting saved as fake PDFs.

   * **Organizes your folders:** Turns course web pages into clean notes, sorts files into numbered folders (from course info through exam review), builds your course index and deadline calendar (`course.ics`), and keeps any custom file names you lock in.

2. **Strictness Levels & Source Lock:**

   * Keeps your three strictness modes (Open Study, Research, and Locked Workspace) organized across your main readings and secondary papers. If you drop a locked workspace down to a looser level, it asks you to confirm first so you do not accidentally lose track of your sources.

3. **Free-First Research & AI Summary Separation:**

   * Defaults to free research paths (direct Scopus, Omni, and Zotero searches or free Gemini Web prompts). Optional paid Deep Research API runs stay off unless you explicitly turn them on with your own key.

   * Any AI-generated discovery summary goes into its own separate folder and stays unchecked by default in NotebookLM, so AI notes never mix with real peer-reviewed papers in Level 3 work.

4. **Built-In uOttawa Course Standards:**

   * Every new course folder starts with compact built-in rules based on three uOttawa engineering courses: clear technical communication (*GNG5301*), academic integrity and owning your work aloud (*ITD7100*), and full-text research habits (*ELG/GNG 5301 Research Skills*).

</details>

## Honest Limits

* **Still follow your prof's AI rules:** The plugin skips graded Brightspace links and keeps drafts tied to real readings, but you are still responsible for getting instructor approval, disclosing AI use, and explaining your own arguments.

* **No paid API keys needed:** Optional paid deep-research features stay off by default, and the standard workflow works right out of the box with no extra Python packages to install.

* **Occasional re-login:** The plugin never saves your passwords. When a Brightspace or NotebookLM login expires, it simply asks you to sign in again in your browser.

## Documentation & License

* [**Release v0.6.1**](https://github.com/Pyranpu/brightspace-study-sync/releases/latest) | [**CHANGELOG.md**](CHANGELOG.md)

* [**Manifest & CLI Schema**](docs/MANIFEST_SCHEMA.md)

* [**Extensions Guide**](docs/EXTENSIONS.md)

* [**Claude Code Adapter**](extensions/claude-code/CLAUDE.md)

* [**Contributing Guide**](CONTRIBUTING.md)

MIT License. See [LICENSE](LICENSE).
