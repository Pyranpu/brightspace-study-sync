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

**Brightspace Study Sync v0.8.0 is out.**

If you opened the plugin before and wondered what to click first, this release fixes that:
- New **`/features`** command: paste it as line 1 of a chat for a plain-English map of every feature, quick zoom-ins (`/features quota`, `/features notebooklm`, `/features study`), and copy-ready next steps.
- **Clearer Study Panel:** NotebookLM setup banner, collapsible **What is this Study Panel?** help, **Launch 6-Step Tour**, clearer labels (**Source Rules (Strictness Level)**, **Copy Context Packet**), and **Copy Pair Code** right inside **Settings**.
- **2-way NotebookLM setup:** create a notebook automatically via MCP, or paste your manual browser URL straight into Study Panel Settings.
- **Quota-reset loop spelled out:** run out of free Antigravity usage mid-exam week? Keep reading and editing the same local files in Gemini Web via FxckMcp, then jump back into AGY once usage resets.
- **15+ bug and security fixes:** fixed extension toggles, an empty-folder XSS bug, Tutorial Step 5 copy, spaces/underscores in course ZIP imports, real Brightspace `.html` files getting blocked, stale ZIP staging, multi-tab Chrome downloads, and study guide CSV/DOCX quirks.

Free and open source (Python 3.10+). Honest note: Chrome Bridge still loads in Developer mode on Desktop, view-only PDFs stay manual, and always double-check exam formulas against your professor's official sheet.

Download & changelog: https://github.com/Pyranpu/brightspace-study-sync/releases/latest

---

### Français

**Brightspace Study Sync v0.8.0 est disponible.**

Si vous avez déjà ouvert le plugin en vous demandant par où commencer, cette mise à jour règle le problème :
- Nouvelle commande **`/features`** : collez-la à la première ligne d'un chat pour voir un résumé simple de chaque outil, des guides rapides (`/features quota`, `/features notebooklm`, `/features study`) et les prochaines commandes prêtes à copier.
- **Study Panel plus clair :** bannière de configuration NotebookLM, aide repliable **What is this Study Panel?**, bouton **Launch 6-Step Tour**, libellés plus clairs (**Source Rules (Strictness Level)**, **Copy Context Packet**) et **Copy Pair Code** directement dans **Settings**.
- **Création NotebookLM en 2 façons :** création automatique via MCP, ou collage manuel de l'URL de votre navigateur dans les réglages du Study Panel.
- **Continuer quand votre quota AGY atteint la limite :** la boucle AGY -> Gemini Web -> retour sur AGY avec FxckMcp est maintenant expliquée étape par étape pour continuer sur les mêmes fichiers locaux en attendant la réinitialisation du quota.
- **Plus de 15 correctifs et durcissements sécurité :** interrupteurs d'extensions réparés, faille XSS sur noms de dossiers vides corrigée, texte de l'étape 5 du tutoriel mis à jour, imports ZIP avec espaces/tirets bas réparés, vraies pages `.html` Brightspace acceptées, téléchargements Chrome multi-onglets isolés et correctifs CSV/DOCX sur les guides d'étude.

Gratuit et open source (Python 3.10+). Note honnête : l'extension Chrome reste en mode développeur sur ordinateur, les PDF en lecture seule demeurent manuels et vérifiez toujours vos formules d'examen avec la feuille officielle du prof.

Téléchargement et notes de version : https://github.com/Pyranpu/brightspace-study-sync/releases/latest

---

## 4. Discord Status & Bio Hook

**Discord Status** (117 characters, strictly under 128):
```text
Brightspace Study Sync v0.8.0 is live: /features tour, 6-step setup, 15+ fixes, and zero wasted AGY quota when you...
```

**Discord Bio Hook:**
```text
☆ Brightspace Study Sync v0.8.0 | Clean courses & cheat sheets w/ /features + free quota loop ➜ https://github.com/Pyranpu/brightspace-study-sync
```
