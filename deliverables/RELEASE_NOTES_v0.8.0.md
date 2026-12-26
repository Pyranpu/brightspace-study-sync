# Brightspace Study Sync v0.8.0 Release Kit

Ready-to-publish release copy for GitHub Releases, component changelogs, and Discord.

---

## 1. GitHub Release Title & Body

**Release Title:** `Brightspace Study Sync v0.8.0: /features Tour, Clearer Study Panel, and E2E Hardening`

**Release Tag:** `v0.8.0`

### Student Highlights

- **Meet `/features` (interactive tour):** Paste `/features` as the first line of a new chat message for a plain-English map of every tool in this plugin, topic zoom-ins (`/features quota`, `/features notebooklm`, `/features study`), and a copy-ready cheat sheet.
- **Clearer Study Panel onboarding:** First-time courses now show a dismissible NotebookLM setup banner, a collapsible **What is this Study Panel?** help bar, and **Launch 6-Step Tour**. Strictness and context buttons now read **Source Rules (Strictness Level)** and **Copy Context Packet**, and **Copy Pair Code** sits directly in **Study Panel -> Settings**.
- **2-way NotebookLM creation:** Create your course notebook automatically via MCP (`/setupfull course` or `/course-cloud-sync`), or create one manually at `notebooklm.google.com`, copy the URL, and paste it into **Study Panel -> Settings -> NotebookLM URL -> Save**.
- **Every slash command tells you what comes next:** All 13 slash commands now end with a plain-English **What to do next** menu. `/setupfull` drops unexplained model codenames in favor of `"a fast, lightweight model"`, and `course_sync.py status` prints dynamic next-step hints based on your course's actual state.
- **AGY -> Gemini Web -> Back to AGY + FxckMcp quota loop:** Out of free Antigravity usage mid-exam week? `/gemini-refine`, `/gemini-sync`, `/pipeline-sync`, `README.md`, and `docs/USER_GUIDE.md` now spell out the exact 3-step loop to keep working on your same local files via FxckMcp while your quota resets.
- **Smart slide titles & `L03-1` companion grouping in the docs:** `docs/USER_GUIDE.md` now documents inside-file slide/chapter title extraction and `L03-1` chalkboard/workboard grouping under parent lectures.
- **Chrome Brightspace Bridge popup refresh:** Both the welcome guide and main popup card now include a clickable **Open Study Panel** link that updates automatically if you change your port inside the collapsed custom port box.

### Bug Fixes & Security Hardening

- **Study Panel UI & security:** Fixed the extension toggle wiring bug (switches are now interactive and fire `onChange`), closed an empty-folder-name `innerHTML` XSS bug by switching to `textContent`, fixed Tutorial Step 5 copy (`.md`, `.tex`, `.xlsx` compile zone) and Steps 4-6 view switching with auto-opening `<details>`, fixed stale banners and `.banner` wrapping, added an in-memory dismiss fallback and clipboard fallbacks for sandboxed iframes, updated `.view-nav` to 2 columns matching `Sources` and `Queue Studio`, and fixed undefined CSS tokens (`--border-subtle`, `--surface-input`).
- **Import & Chrome Bridge reliability:** Fixed space, underscore, and Windows reserved course-code crashes during ZIP and single-file imports; fixed the over-broad Brightspace `.html` wrapper regex so real `/viewContent/` and `/topics/files/download/` HTML files import cleanly; cleared dirty ZIP extraction staging per import and checked `ingest` return codes; added Screen 2 integrity checks to single-file extension imports (blocking 0-byte and HTML SSO login files); and fixed multi-tab download isolation and fast/redirected download races.
- **Compilers, CLI & source locking:** Fixed study guide comma-bullet CSV hijacking and `anki_paper` DOCX export; updated `cmd_status` for 2-level `<Folder>/<Course>` discovery and `BRIGHTSPACE_COURSES_ROOT`; updated `compute_lock_status` to migrate strictness configs, filter quarantined discovery reports and forbidden Drive filenames, and allow `.jpeg` images; and stopped `/api/upload` from returning deleted ephemeral temp paths.
- **New-user E2E audit suite:** Added `tests/test_new_user_e2e_audit.py` to test the full 5-stage new-user path cleanly without touching real course folders.

### Upgrade Commands

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.8.0/install.ps1 | iex
```

**macOS / Linux (Bash):**
```bash
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.8.0/install.sh | bash -s -- --ref v0.8.0
```

**Standalone Browser Mode (no Antigravity needed):**
```powershell
# Windows (PowerShell)
$env:BRIGHTSPACE_INSTALL_TARGET="standalone"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.8.0/install.ps1 | iex
```
```bash
# macOS / Linux (Bash)
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.8.0/install.sh | bash -s -- --target standalone --ref v0.8.0
```

**Chrome Brightspace Bridge:** Open `chrome://extensions/` and click the reload icon on **Chrome Brightspace Bridge** after updating.

### Honest Limits

- **School Brightspace layouts & view-only PDFs:** Brightspace URL patterns vary by university. View-only PDFs with downloads disabled stay manual, and this tool never bypasses campus permissions.
- **Local vs. cloud speed:** Local ZIP screening and sorting usually take under a minute on a laptop; uploads to Google Drive and NotebookLM still depend on your connection speed and Google API limits.
- **Google quotas & browser limits:** Free accounts share Google's standard rate limits, and Gemini Web's Drive reader still enforces a 10 MB per-file download limit (unzip locally first).
- **Desktop-only helpers:** The Chrome Brightspace Bridge uses Developer mode (**Load unpacked**) on Desktop Chrome only. AnkiConnect and Zotero MCP also stay Desktop-only.
- **Optional export tools:** Core sorting needs only Python 3.10+. `.docx` and LaTeX PDF exports need `python-docx` or a local LaTeX compiler.
- **Double-check exam math:** Fast AI models help with practice drills and drafts. Always check final formulas, units, and sign conventions against your professor's official formula sheet.

---

## 2. Per-Component Release Details

### Core CLI & Source Locking
- **Files:** `scripts/course_sync.py`, `scripts/strictness.py`, `tests/test_new_user_e2e_audit.py`
- Dynamic next-step hints in `course_sync.py status`.
- 2-level `<Folder>/<Course>` discovery in `cmd_status` plus `BRIGHTSPACE_COURSES_ROOT` support.
- Consistent `sanitize_windows_segment` handling across ZIP/single-file imports and `cmd_init`.
- `compute_lock_status` calls `migrate_strictness_config`; Drive-only quarantine and forbidden internal filename filtering in `is_item_nlm_supported`; `.jpeg` allowed in `NOTEBOOKLM_ALLOWED_EXTENSIONS`.
- Isolated 5-stage new-user E2E audit suite (`tests/test_new_user_e2e_audit.py`).

### Study Panel Dashboard
- **Files:** `ui/src/index.html`, `ui/src/panel.js`, `ui/src/helpers.js`, `ui/src/panel.css`, `ui/dist/panel.html`, `scripts/study_panel_mcp.py`
- Dismissible NotebookLM setup banner (with in-memory sandboxed iframe fallback), collapsible **What is this Study Panel?** help, and **Launch 6-Step Tour**.
- Updated UI labels: **Source Rules (Strictness Level)**, **Copy Context Packet**, **Gemini Web / Local**, and direct **Copy Pair Code** in Settings.
- Fixed extension toggle argument order, empty folder `innerHTML` XSS, Tutorial Step 5 copy and Steps 4-6 view switching, stale banners, `.banner` wrapping, 2-column `.view-nav`, and undefined CSS tokens.
- Clean per-import ZIP extraction staging, checked `ingest` return codes, Screen 2 checks on single-file extension imports, and safe `/api/upload` `output_path` handling.
- Study guide compiler fix for comma bullets and `anki_paper` DOCX export (`extensions/study-compilers/scripts/compile_study_guide.py`).

### Chrome Brightspace Bridge
- **Files:** `extensions/chrome-brightspace-bridge/`
- Clickable dynamic-port **Open Study Panel** link in both welcome guide and main popup card, clearer Pair Code label (`Study Panel -> Settings -> Copy Pair Code`), and collapsed custom port box.
- Anchored HTML wrapper regex so legitimate `/viewContent/` and `/topics/files/download/` HTML files import cleanly while `Home.htm` shells stay blocked.
- Multi-tab download isolation and fast/redirected download race protection.

### Slash Commands & `/features`
- **Files:** `skills/*/SKILL.md`, `plugin.json`
- New `/features` interactive tour with topic zoom-ins and copy-ready closing menu (placed first in `plugin.json` `suggestedPrompts`).
- Plain-English **What to do next** sections added to all 13 slash commands.
- 2-way NotebookLM creation notes and AGY -> Gemini Web -> back to AGY + FxckMcp quota-reset guides.
- Replaced `"Neon Low"` in `skills/setupfull/SKILL.md` with `"a fast, lightweight model"`.

### Docs & Guides
- **Files:** `README.md`, `CHANGELOG.md`, `docs/SETUP_GUIDE.md`, `docs/USER_GUIDE.md`, `docs/FXCKMCP_BRIDGE.md`, `docs/EXTENSIONS.md`, `extensions/chrome-brightspace-bridge/README.md`, `install.sh`
- Full `v0.8.0` version alignment (keeping historical audit filenames like `docs/CHROME_EXTENSION_AUDIT_v0.7.5.md` unchanged).
- Fixed `Gemini Web / Local` toggle name in `docs/USER_GUIDE.md` and added smart inside-file slide-title extraction plus `L03-1` companion grouping in Section 1.
- Added **Honest Limits** to `README.md` and verified direct `Copy Pair Code` plus dynamic custom-port popup notes across setup and extension docs.

---

## 3. Discord Community Release Post (English + French)

### English

> **What it does:** Turns a messy Brightspace course download into a clean study folder and a personal AI study space that only uses your real professor's notes.

If you have ever dug through randomly named course files at midnight or gotten made-up answers from generic AI chat, this free tool handles the boring setup for you:

- 📂 **Auto-organized folders:** Downloads your course files, gives them readable names, sorts lectures/labs/assignments into clean folders, and automatically skips quizzes and graded homework links.
- 🎛️ **Simple visual dashboard:** Pick exactly which lectures you want the AI to read so answers stay focused on what is actually on your midterm.
- 🧭 **Built-in step-by-step tour:** New update adds a friendly walkthrough and feature guide so you always know what to click next, even on your very first try.
- 📝 **Exam-ready study tools:** Make flashcards, quizzes, and compact cheat sheets pulled straight from your professor's slides.

Try the live demo first (no install needed): https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c
Get it free on GitHub: https://github.com/Pyranpu/brightspace-study-sync

Free and open source. Always double-check exam formulas against your professor's official sheet.
Reply or DM if you want help setting it up.

---

### Français

> **Ce que ça fait :** Transforme un téléchargement Brightspace en désordre en dossier d'étude bien rangé et en espace d'étude IA qui utilise seulement les vraies notes de ton prof.

Si tu as déjà perdu du temps à chercher des fichiers mal nommés à minuit ou reçu des réponses inventées par une IA générique, cet outil gratuit fait le ménage à ta place :

- 📂 **Dossiers triés automatiquement :** Range tes cours, labos et devoirs dans des dossiers clairs avec des noms lisibles, et ignore automatiquement les quiz et travaux notés.
- 🎛️ **Tableau de bord simple :** Choisis exactement quels cours l'IA peut lire pour garder tes réponses centrées sur la matière de ton examen.
- 🧭 **Visite guidée intégrée :** Cette mise à jour ajoute un guide étape par étape pour que tu saches toujours quoi cliquer ensuite, même dès la toute première utilisation.
- 📝 **Outils prêts pour l'examen :** Crée des cartes mémoire, des quiz et des feuilles de triche basés directement sur les diapositives de ton prof.

Essaie la démo en ligne (sans installation) : https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c
Téléchargement gratuit sur GitHub : https://github.com/Pyranpu/brightspace-study-sync

Gratuit et open source. Vérifie toujours tes formules d'examen avec la feuille officielle du prof.
Réponds ici ou envoie un DM si tu veux de l'aide pour l'installer.

---

## 4. Discord Status & Bio Hook

**Discord Status** (`110` characters, strictly under `128`):
```text
🫵 See BIO | Turn any Brightspace course... [FREE] into your new study method. Uses only your real class notes.
```

**Alternate Discord Statuses** (both under `128` characters):
```text
🫵 See BIO | Stop digging through Brightspace... [FREE] tool sorts your classes and builds study guides from real notes.
```
```text
🫵 See BIO | Tired of AI making up answers?... [FREE] study setup that only reads your real professor notes.
```

**Discord Bio Hook:**
```text
☆ Brightspace Study Sync | [FREE] w/ Built-In Tour & Real Course Notes ➜ https://github.com/Pyranpu/brightspace-study-sync
```

**Alternate Bio Hook:**
```text
☆ Free Study Setup | Brightspace Study Sync w/ Step-by-Step Guide & Real Notes ➜ https://github.com/Pyranpu/brightspace-study-sync
```
