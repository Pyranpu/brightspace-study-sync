<div align="center">

# Optional 24/7 FxckMcp Local Bridge (Dual-Access Gemini Web)

**[Home](../README.md)** | **[Setup Guide](SETUP_GUIDE.md)** | **[User Guide](USER_GUIDE.md)**

</div>

---

Connect **Gemini Web** (`gemini.google.com`) directly to a jailed local PC course or project folder alongside **Google Drive** using [FxckMcp](https://github.com/zackruce/fxckmcp) and **Tailscale Funnel** (compatible with Brightspace Study Sync `v0.8.0`).

> **Strictly Optional:** Brightspace Study Sync works out of the box without FxckMcp. Enable this bridge only if you want Gemini Web to read and edit local course files directly in the same browser chat as Google Drive.

## Quick Install via Antigravity (Copy-Ready Prompt)

Paste this prompt into Antigravity to have it check prerequisites and configure the optional FxckMcp bridge for you:

```text
Check my Git, Node.js (18+), and Tailscale setup, clone FxckMcp into ~/.fxckmcp-app, enable Tailscale Funnel on port 9494, and configure silent 24/7 auto-start jailed strictly to my chosen study folder without --rotate-token. Follow ~/.gemini/config/plugins/brightspace-study-sync/docs/FXCKMCP_BRIDGE.md and verify with node fxckmcp.js status --port 9494.
```

---

## 1. Why Dual-Access Gemini Web Matters

- **Local PC + Google Drive in one chat:** Gemini Web can read and edit both your jailed local PC course/project folder and your Google Drive files in the same browser session, spending **zero Antigravity quota** for daily reading, organizing, and drafting.
- **Bypasses Drive-only limits:** Uploading and organizing a full course solely through Gemini Web + Google Drive takes roughly **200 manual confirmation clicks (~13 minutes)** and hits Drive's **10 MB per-file download limit**. The local FxckMcp bridge supports a **50 MB local body limit**, **~91% gzip compression**, and a **55-second shell timeout** tuned safely under Gemini Web's 60-second cutoff.
- **Clear boundaries:** FxckMcp is strictly opt-in. It does **not** replace Antigravity 1-click Brightspace ingestion, the SEP-1865 Study Panel, or Desktop Anki/Zotero sync when the bridge shell is OFF.

### FxckMcp vs. Gemini Task-Folders

Gemini's built-in **Task-Folders** (native connected local folders) complement FxckMcp rather than replacing it:

| Dimension | FxckMcp | Gemini Task-Folders |
| :--- | :--- | :--- |
| **Where it works** | All Gemini Web chats (standard + Task) | Task chats only |
| **Folder scope** | Single active jailed project/study root | Any connected folder(s), expandable on demand |
| **Google Drive bridge** | None (local + HTTPS fetch only) | Native PC <-> Drive upload, download, and Workspace export (`.docx`, `.xlsx`, `.pptx`, `.pdf`) |
| **Git & dev tooling** | Dedicated Git tools (`status`, `diff`, `log`, `blame`, `branches`), compact trees, Rust search, batch ops | Via PowerShell commands only |
| **Processes & REPLs** | OS process list/kill and interactive background REPLs (Python, Node, SQLite) | Sandboxed non-interactive PowerShell (network requires explicit approval) |
| **Media & doc inspection** | Native text, image, PDF, DOCX, and XLSX extraction/creation | Native text, code, image, PDF, Office, audio, and video inspection |

- **Use FxckMcp** for daily repo work, structured Git checks, Rust-accelerated search, interactive dev servers/REPLs, and `.sync_staging/ANTIGRAVITY_CONTEXT.md` handoffs across all Gemini Web chats.
- **Use Task-Folders (Task chats only)** to upload/download binary files directly between your PC and Google Drive (no base64 workarounds), export Google Docs/Sheets/Slides straight to local files, inspect local audio/video, or work in folders outside your FxckMcp jail (such as `Downloads` or `Documents`).
- **Never base64-stream binaries over FxckMcp Shell:** In Task chats, transfer binaries directly through Task-Folders; in standard Gemini Web chats, use `global_drive_sync.py`, browser drag-and-drop, or Google Drive for Desktop.

![Queue Studio with Live Local FxckMcp Bridge](../assets/screenshots/05-queue-studio-fxckmcp.png)

---

> **Quick Switch When AGY Hits Its Limit (Already Set Up?):**
> - **Keep Safe Read-Only ON for Q&A** (or flip briefly to **Jailed Coding** on your local `127.0.0.1:9494` dashboard when you want Gemini Web to edit files inside your course folder).
> - **Open Gemini Web** and point it at your course folder (e.g., *"Read my `CVG4150` notes and help me finish my cheat sheet draft"*). It edits the exact same local files as Antigravity while your AGY quota resets. You can also toggle **Gemini Web / Local** in the Study Panel Queue Studio to build matching prompts.
> - **Return to AGY once quota refreshes:** Reopen Antigravity and pick up from those updated local files for heavy builds like `.docx` compilation, Excel walkthroughs, or Anki pushes.

## 2. Step-by-Step 24/7 Headless Setup

### Prerequisites
1. **Git:** Install on Windows with `winget install --id Git.Git -e --source winget` (macOS: `xcode-select --install`; Linux: `sudo apt install git`).
2. **Node.js 18+:** Download from [nodejs.org](https://nodejs.org/) or install on Windows with `winget install OpenJS.NodeJS.LTS`.
3. **Tailscale (Free Personal Plan):** Install [Tailscale](https://tailscale.com/download) (`winget install Tailscale.Tailscale` on Windows), sign in, verify `tailscale status`, and open the **Tailscale Admin Console -> DNS** to enable both **MagicDNS** and **HTTPS Certificates**.
4. **FxckMcp (zero npm dependencies):** Clone [FxckMcp](https://github.com/zackruce/fxckmcp) into `~/.fxckmcp-app` (no `npm install` needed):
   ```powershell
   # Windows (PowerShell)
   git clone https://github.com/zackruce/fxckmcp.git "$env:USERPROFILE\.fxckmcp-app"
   ```
   ```bash
   # macOS / Linux
   git clone https://github.com/zackruce/fxckmcp.git ~/.fxckmcp-app
   ```

### Windows 24/7 Headless Setup (Recommended)

1. **Enable persistent Tailscale Funnel once:**
   ```powershell
   tailscale funnel --bg 9494
   ```
   *(If Tailscale prompts with a one-time tailnet Funnel approval URL in your terminal, open it in your browser and click approve.)*

2. **Install silent background auto-start (explicitly omitting `--rotate-token`):**
   Jail FxckMcp strictly to your study or project folder (never `C:\` or your entire home directory). If you work across both `Brightspace-Courses/` and `Projects/`, jail FxckMcp to their clean shared parent folder (for example, `~/Documents/Study-Workspaces`) so Gemini Web can reach every active workspace without re-jailing, and keep sensitive files (such as recovery codes or keys) outside that folder. **Do not pass `--rotate-token`** so your Gemini Web connector URL stays permanent across reboots:
   ```powershell
   cd "$env:USERPROFILE\.fxckmcp-app"
   node fxckmcp.js install-autostart "D:\Path\To\Your\StudyFolder" --funnel
   ```

3. **Start the silent startup entry detached (no reboot needed):**
   Allow ~5 to 6 seconds for cold-start warm-up before checking status. From an interactive desktop PowerShell you can run `Start-Process`, or from an AI agent / non-interactive shell use WMI `Win32_Process.Create` so FxckMcp stays alive after the shell exits:
   ```powershell
   $vbs = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\FxckMcp.vbs"
   Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = "wscript.exe `"$vbs`"" }
   Start-Sleep -Seconds 6; node fxckmcp.js status --port 9494
   ```

4. **Copy your public MCP URL into Gemini Web:**
   Open `http://127.0.0.1:9494` in your local browser, click **Copy MCP URL** (`https://<pc>.<tailnet>.ts.net/mcp/<token>`), and add it in Gemini Web under **Settings / Connectors / Custom Apps**.

### macOS and Linux Setup

macOS (`launchd` LaunchAgent) and Linux (`systemd --user`) use the exact same install command from inside `~/.fxckmcp-app`:

```bash
tailscale funnel --bg 9494
cd ~/.fxckmcp-app
node fxckmcp.js install-autostart "/path/to/your/StudyFolder" --funnel
sleep 6
node fxckmcp.js status --port 9494
```

### Optional: Unattended Reboot Survival (Campus / Phone Access)

If you want your home PC bridge to stay reachable from campus or your phone after reboots or idle periods:
1. In the **Tailscale system tray** menu, open **Preferences** and enable **Run unattended**.
2. In the **Tailscale Admin Console -> Machines**, open your PC's menu (`...`) and choose **Disable key expiry**.
3. In Windows **Power & Sleep** settings, set **When plugged in, put my device to sleep after** to **Never**.
4. *(Optional)* Add a **Windows Task Scheduler** task triggered **At startup** with **"Run whether user is logged on or not"** and a **30-second delay** pointing to `FxckMcp.vbs` so the bridge starts even before desktop sign-in.

---

## 3. Safe Daily Operating Habit

- **Bookmark both local dashboards:** Save `127.0.0.1:9495` (Brightspace Study Panel) and `127.0.0.1:9494` (FxckMcp Local Bridge) in your PC browser. Both dashboards are loopback-only and reject tunneled traffic by design.
- **Default to Safe Read-Only + Shell OFF:** Keep **Safe Read-Only** mode active and **Shell OFF** during normal studying and Q&A.
- **Toggle Jailed Coding briefly only for edits:** Switch to **Jailed Coding** only when asking Gemini Web to write or edit local files inside your jailed folder, then flip straight back to **Safe Read-Only** afterward.
- **Keep Auto-Approve Hints ON:** Enable **Auto-Approve Hints** so Gemini Web can chain read-only file lookups cleanly without constant popups.

---

## 4. 30-Second Triage Checklist

Run these three commands from your FxckMcp folder (`~/.fxckmcp-app`) whenever something feels off:

```powershell
node fxckmcp.js doctor --port 9494
node fxckmcp.js status --port 9494
node fxckmcp.js logs --lines 50
```

---

## 5. Verified Troubleshooting Matrix

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| **Works once, then breaks on restart** | `--cloudflare` generates random URLs or `--rotate-token` changes the MCP token on reboot. | Use `--funnel` and omit `--rotate-token` when running `install-autostart`. |
| **Right after launching `FxckMcp.vbs`, `status` shows `ECONNREFUSED` or Gemini returns `MCP session with server terminated`** | Normal ~5 to 6 second cold-start / post-restart session reset. | Wait 5 to 6 seconds and retry the prompt once; Gemini reconnects automatically. |
| **Public Funnel URL returns `502 Bad Gateway` after restarting from an agent terminal** | Tailscale Funnel is active, but the local FxckMcp process exited when the spawning subshell closed. | Launch `FxckMcp.vbs` detached via WMI `Win32_Process.Create` (without `--rotate-token`), wait 6 seconds, and verify `node fxckmcp.js status --port 9494` stays `ONLINE` in a new shell call. |
| **`Cannot find module '...fxckmcp.js'`** | Command ran from your home directory instead of the FxckMcp install folder (`~/.fxckmcp-app`). | `cd` into your FxckMcp install folder first, then rerun. |
| **Gemini rejects URL / `127.0.0.1`** | Local loopback URLs are unreachable from Gemini's cloud servers. | Paste the public `https://<pc>.<tailnet>.ts.net/mcp/<token>` URL from **Copy MCP URL**, never `127.0.0.1`. |
| **Gemini `write_file` returns `This website is inaccessible` (`PERMISSION_DENIED`)** | Gemini Web's outbound tool filter blocks payloads containing literal loopback HTTP URLs. | Write `127.0.0.1:9494` without the `http://` scheme or split the URL string when writing via Gemini Web. |
| **Funnel is on locally, but external HTTPS times out or resets** | MagicDNS, HTTPS Certificates, or one-time Funnel approval is incomplete. | Enable **MagicDNS** and **HTTPS Certificates** in Tailscale Admin Console, approve the one-time tailnet Funnel URL, and verify `tailscale funnel status`. |
| **OAuth redirect loop or `"Account linking is required"`** | Browser ad/tracking blockers or blocked pop-ups/third-party cookies during connector linking. | Pause ad/tracking blockers for `gemini.google.com`, allow pop-ups and third-party cookies during linking, click **Try again** once, and register the connector in a desktop browser. |
| **Connector saved, but new Gemini chat ignores local files** | Stale Gemini connector cache in an open tab. | Toggle FxckMcp Off -> On in Gemini **Connectors / Custom Apps** and hard-refresh (`Ctrl+Shift+R`). |
| **Permission error on edits or commands** | Bridge is still in **Safe Read-Only** mode or target path is outside the Folder Jail. | Switch temporarily from **Safe Read-Only** to **Jailed Coding** at the local `127.0.0.1:9494` dashboard and confirm the target is inside your jailed folder. |
| **Cannot open dashboard from phone** | Intentional local-only security hardening. | Open the dashboard (`127.0.0.1:9494`) only on your host PC; tunneled/proxy headers are rejected by design. |
| **Bridge drops after sleep or reboot** | Tailscale sleeps or PC suspends when idle. | Enable Tailscale **Run unattended**, disable plugged-in Windows sleep, and optionally configure the startup Task Scheduler entry. |
