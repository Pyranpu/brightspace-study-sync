# Chrome Extension Bridge 6-Pillar Audit (v0.7.5)

Date: 2026-12-24
Scope: `extensions/chrome-brightspace-bridge/`, `/api/extension/*` loopback bridge and import helpers in `scripts/study_panel_mcp.py`, archive/atomic-write helpers in `scripts/course_sync.py`, and the Settings drawer bridge row in `ui/src/{index.html,panel.js,panel.css}`.

## Summary of Findings

| Severity | Found | Fixed | Open |
| --- | ---: | ---: | ---: |
| Critical | 0 | 0 | 0 |
| High | 4 | 4 | 0 |
| Medium | 6 | 6 | 0 |
| Low | 2 | 2 | 0 |
| **Total** | **12** | **12** | **0** |

## Findings by Pillar

### Pillar 1: MV3 Lifecycle & `chrome.storage.session` Durability
1. **[Medium] Fixed - Interrupted downloads leaked `pending_dl_*` keys in `chrome.storage.session`.**
   - File: `extensions/chrome-brightspace-bridge/chrome-extension/background.js`
   - Fix: Remove `pending_dl_${delta.id}` when `delta.state.current === "interrupted"` as well as `"complete"`.
2. **[Medium] Fixed - Race between `queueSyncDownload()` and `chrome.downloads.onCreated` when Auto-Sort is enabled.**
   - File: `extensions/chrome-brightspace-bridge/chrome-extension/background.js`
   - Fix: Store a short-lived `pending_url_<hash>` guard in `chrome.storage.session` before calling `chrome.downloads.download()` (removed in `finally` / after `pending_dl_${downloadId}` is written), mark explicit entries with `explicit: true`, and preserve guarded metadata in `onCreated` instead of overwriting with active-tab context.
3. **[Low] Fixed - Silent port clamping UX in popup Settings.**
   - File: `extensions/chrome-brightspace-bridge/chrome-extension/popup.js`
   - Fix: When the entered port is non-integer or outside `1024..65535`, update the input value and display a clear warning instead of silently overriding.
4. **[Low] Fixed - `manifest.json` host permission pinned to port `9495`.**
   - File: `extensions/chrome-brightspace-bridge/chrome-extension/manifest.json`
   - Fix: Changed `"http://127.0.0.1:9495/*"` to `"http://127.0.0.1/*"` so user-configured loopback ports work cleanly while `background.js` strictly enforces `127.0.0.1` and port range `1024..65535`.

### Pillar 2: Origin, Host, Token, and Downloads-Boundary Security
5. **[High] Fixed - `_validate_download_file_path()` did not reject relative paths, NTFS alternate data streams, or non-regular files.**
   - File: `scripts/study_panel_mcp.py`
   - Fix: Require `candidate.is_absolute()`, reject any `:` outside a leading Windows drive prefix (`C:\`), keep `..` traversal rejection and canonical `resolve()` boundary check against allowed Downloads roots, and verify `not resolved.is_symlink()` and `stat.S_ISREG(resolved.lstat().st_mode)`.
6. **[High] Fixed - `cmd_sync()` did not reject Unix symlink entries inside ZIP archives, and Zip-Slip/corrupt ZIP errors returned HTTP `500` instead of `400`.**
   - Files: `scripts/course_sync.py`, `scripts/study_panel_mcp.py`
   - Fix: Reject `stat.S_ISLNK((member.external_attr >> 16) & 0o170000)` in `cmd_sync()`. Map `BadZipFile`, `Unsafe zip`, `escapes extract_dir`, and `Bad CRC` subprocess failures to `ValueError` in `_tool_app_import_brightspace_zip()` so `/api/extension/import` returns HTTP `400` cleanly.
7. **[Medium] Fixed - Extension message handlers lacked sender ID/context restrictions and strict URL parsing for custom origins.**
   - File: `extensions/chrome-brightspace-bridge/chrome-extension/background.js`
   - Fix: Verify `sender.id === chrome.runtime.id`, reject `BSS_TEST_CONNECTION` and `BSS_REGISTER_ORIGIN` when `sender.tab` is present (extension popup only), and validate custom origins with `new URL()` (`https:`, exact `u.origin === raw`, no credentials).
8. **[Medium] Fixed - Proxy header check missed `X-Real-IP`, OPTIONS preflight lacked `Access-Control-Max-Age`, and `_extension_bridge_meta()` hardcoded port `9495`.**
   - File: `scripts/study_panel_mcp.py`
   - Fix: Reject `X-Real-IP` alongside `X-Forwarded-For` and `Forwarded` across `_reject_extension_if_unsafe()`, `do_OPTIONS()`, and `_reject_if_unsafe()`. Add `Access-Control-Max-Age: 600` to OPTIONS `204` responses. Track `_ACTIVE_HTTP_PORT` in `serve_http()` so `build_state()` reports the actual bound port.

Verified intact:
- Strict `^chrome-extension://[a-p]{32}$` CORS allowlist; all `http`/`https` web origins return `403`.
- Constant-time token verification via `hmac.compare_digest`.
- Unauthenticated `GET /` and `GET /api/health` never expose the extension pair token.

### Pillar 3: Brightspace DOM / Shadow DOM & SPA `MutationObserver` Performance
9. **[Medium] Fixed - `MutationObserver` self-triggered scans on injected UI nodes and SPA URL changes left stale tab context.**
   - File: `extensions/chrome-brightspace-bridge/chrome-extension/content.js`
   - Fix: Tag injected button hosts and toast host with `data-bss-bridge-ui="1"` and skip observer mutations containing only bridge UI nodes. Track `lastReportedUrl`, listen to `popstate`/`hashchange`, and compute `extractCourseInfo()` dynamically inside button click handlers. Debounce (200ms) and `requestAnimationFrame` batching preserved.

Verified intact:
- `popup.js` invokes `chrome.permissions.request()` synchronously inside the click handler before any `await`.
- Shadow DOM (`mode: "open"`) isolates button and toast styles from Brightspace CSS.

### Pillar 4: Assessment & LTI Double-Blocking Integrity
10. **[High] Fixed - Server-side extension import blocking was narrower than client-side blocking.**
    - File: `scripts/study_panel_mcp.py`
    - Fix: Added `_is_excluded_extension_download()` used by both `_tool_app_import_brightspace_file()` and `_handle_api_extension_import()`. In addition to `course_sync._is_excluded_assessment()`, it blocks `/d2l/lms/dropbox/`, `mobius.cloud`, `pearson.com`, `wiley.com`, and all non-lecture-media `/lti/` URLs (preserving Kaltura/MediaSpace/Panopto/Echo360/recording/video exceptions), returning HTTP `403`.

### Pillar 5: Concurrency & Windows File-Locking Resilience
11. **[High] Fixed - Concurrent first-time imports to the same new course raced on `course_sync.py init`, and `_persist_last_course_dir()` wrote `user_profile.json` outside `_STATE_IO_LOCK`.**
    - Files: `scripts/study_panel_mcp.py`, `scripts/course_sync.py`
    - Fix: Serialized `_resolve_or_init_extension_course()` with `_COURSE_INIT_LOCK`. Wrapped `_persist_last_course_dir()` with `_STATE_IO_LOCK`. Added bounded retry (5 attempts with 10-50ms backoff on `PermissionError`) around `os.replace()` in `course_sync.save_json_atomic()`.

### Pillar 6: Offline/Error UX & Zero-RAM Large-ZIP Handoff
12. **[Medium] Fixed - Missing `AbortController` timeouts and `downloads.search()` error/state guard in `background.js`.**
    - File: `extensions/chrome-brightspace-bridge/chrome-extension/background.js`
    - Fix: Added 5s timeout to `testConnection()` and 120s timeout to `syncCompletedDownload()` using `AbortController`, plus `try/catch` and `item.state !== "complete"` guard around `chrome.downloads.search()`.

Verified intact:
- Zero RAM blob copying: completed downloads pass only `downloadItem.filename` (local path) to `/api/extension/import`.
- Downloads source files are copied (never moved) so Chrome Downloads history stays intact.
- Clean offline notification, `OFF` badge, tab toast, and `syncHistory` entry when the loopback panel is closed.

## Automated Chrome `--load-extension` Mock Fixture Test

- Installed binary: `Google Chrome 159.0.8154.113` (`C:\Program Files\Google\Chrome\Application\chrome.exe`).
- Result: Branded Google Chrome 159 explicitly ignores `--load-extension` on the command line:
  ```text
  WARNING:chrome\browser\extensions\extension_service.cc:427] --load-extension is not allowed in Google Chrome, ignoring.
  ```
- Only the 3 built-in Chrome component extension service workers loaded under the temp `--user-data-dir` profile; unpacked sideloading via CLI flag is blocked by Chrome 159 policy.
- Fallback verification (Node.js v26.13.1 `vm` harness): Executed the real `content.js` and `background.js` scripts against a realistic mock Brightspace DOM and Chrome API surface. Confirmed:
  - Shadow DOM (`mode: "open"`) button injection on TOC `Download All`, lecture PDF, Kaltura media LTI, and dynamically SPA-inserted PDF links.
  - Zero button injection on quiz (`/d2l/lms/quizzing/`), dropbox (`/d2l/lms/dropbox/`), Gradescope, and generic `/lti/` links.
  - Self-mutation filter prevents redundant scans after bridge UI injection.
  - Tab context (`org_unit_id`, `course_code`) reporting and fresh click payload generation.
  - Sender guard denies content-script tabs access to `BSS_TEST_CONNECTION` and `BSS_REGISTER_ORIGIN`.
  - Interrupted downloads clear `pending_dl_*` from `chrome.storage.session`.
  - Offline loopback fetch logs `offline` in `syncHistory` and triggers `BSS Study Panel Offline` notification.

## Stress & Security E2E Results (`tests/test_stress_e2e.py`)

All 6 test methods passed in `8.937s`:
- `test_concurrent_same_course_imports_zero_lost_entries`: 12 parallel imports into new course `CVG5001` -> 12/12 HTTP `200`, 12/12 manifest entries, all Downloads source files preserved.
- `test_concurrent_cross_course_imports_16_courses`: 16 distinct courses imported concurrently -> 16/16 HTTP `200`, isolated manifests with 1 entry each.
- `test_sha256_duplicate_idempotency_preserves_downloads`: Identical-byte copy returns `duplicate_skipped`, single stored copy in `sources/`, both Downloads source files preserved.
- `test_zip_nested_unicode_zip_slip_symlink_and_corrupt`: Nested/Unicode ZIP extracts cleanly; Zip-Slip (`../../evil.txt`), Unix symlink entry, and corrupt ZIP all return HTTP `400` with zero path escape.
- `test_offline_server_refused_cleanly`: Closed loopback port raises clean connection refusal.
- `test_adversarial_security_matrix`: Validates OPTIONS preflight matrix (`204` vs `403`), web/loopback/malformed Origins (`403`), spoofed Host (`403`), `X-Forwarded-For`/`Forwarded`/`X-Real-IP` (`403`), missing/invalid token (`403`), unauthenticated HTTP zero token leak, path traversal/relative/ADS/symlink boundary checks (`403`), assessment & LTI blocking (`403`) plus Kaltura lecture media exception (`200`), active port reporting in `_extension_bridge_meta()`, and body limits (`413` > 64 KB, `400` empty/malformed JSON).
