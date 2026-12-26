# Chrome Brightspace Bridge (MV3 Extension)

One-click Brightspace content sync from Chrome directly to the local Brightspace Study Sync Study Panel (`http://127.0.0.1:9495`, or your custom port) in `v0.8.1`.

## Setup

1. Open Chrome and navigate to `chrome://extensions/`.
2. Enable **Developer mode** in the top-right corner.
3. Click **Load unpacked** and select:
   `extensions/chrome-brightspace-bridge/chrome-extension/`
4. Start the local Study Panel server in standalone mode (default port `9495`).

## Pairing

1. Open **Study Panel -> Settings -> Copy Pair Code** directly in Settings (reads your local persistent token stored in `~/.brightspace-study-sync/extension_token.json`).
2. Click the **Chrome Brightspace Bridge** toolbar icon in Chrome, paste the pair code, and click **Save & Test**.
3. If you run the Study Panel on a custom port, expand the collapsed custom port box inside the popup and update the port; the clickable **Open Study Panel** link in both the welcome guide and main popup card updates automatically to match your configured port.
4. Confirm the status pill switches to **Connected**.

## Optional Custom Brightspace Domain

The extension includes default permissions for `*.brightspace.com` and `*.d2l.com`. If your school uses a custom Brightspace hostname, open the extension popup while viewing that course page and click **Enable on this Brightspace domain**. Chrome prompts for host access strictly for that origin and registers the content script dynamically.

## Privacy & Security

- **Loopback Only:** All API calls go strictly to `http://127.0.0.1:<port>/api/extension/*`. Zero cloud servers or external telemetry are used.
- **Persistent Pair Token:** Stored locally at `~/.brightspace-study-sync/extension_token.json` (mode `0600` on POSIX). Requests require `X-BSS-Extension-Token`, validated via constant-time comparison.
- **Strict Origin & Proxy Checks:** Only `chrome-extension://<id>` origins (or empty origin) are accepted. All `http://` and `https://` web origins and proxy headers (`X-Forwarded-For`, `Forwarded`) are rejected with HTTP `403`.
- **Dual Downloads Cleanup Controls:** Files are copied safely into `sources/<category>/` with SHA-256 deduplication and verified `200 OK` before any cleanup runs. By default, clicking **Sync to BSS** removes the leftover copy from your Downloads folder (`cleanupExplicitSync: true`), while clicking Brightspace's native Download button keeps your Downloads copy intact (`cleanupNativeDownload: false`). Both toggles can be flipped anytime inside the extension popup alongside the built-in **Welcome & Walkthrough Guide**. Files outside the allowed Downloads boundary (including symlink escapes) are rejected.

## Assessment Blocking

Both the content script, background worker, and local Python server block quizzes (`/d2l/lms/quizzing/`), exams, surveys (`/d2l/lms/survey/`), Gradescope, Crowdmark, Mobius, WeBWorK, and graded `/lti/` links. Sync buttons are never injected on those pages, and server-side import requests matching excluded assessments return HTTP `403`.
