Package your latest Claude Code output (or a chosen file snippet) and rough feedback comments into a compact Gemini handoff prompt locally (Antigravity's browser subagent and Study Sources panel are Antigravity-only, so Claude Code packages the packet for manual paste into Gemini web):

1. Run the stdlib packager with `--claude-fallback --copy` to build the handoff packet, save an audit copy under `.brightspace-sync/gemini_refinements/`, and copy it to your clipboard when available:
   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/gemini_refine.py" package \
     --workspace "." \
     --comments "<user_feedback_comments>" \
     --output-text "<trimmed_latest_output>" \
     --mode "continue" \
     --copy \
     --claude-fallback
   ```
   *(Pass `--input-file "<path>"` instead of `--output-text` when refining a specific file or diff, and `--mode "new"` when starting a fresh Gemini chat.)*
2. Show the user the saved `.handoff.md` file path (and confirm if copied to clipboard) so they can paste it into `https://gemini.google.com/app`.
3. When the user pastes back Gemini's refined prompt, record and sanitize it (`gemini_refine.py record-response --workspace "." --entry-id "<entry_id>" --response-text "<reply>"`) so bare `/commands` and `@mentions` stay unquoted, display it cleanly, and **wait for explicit user approval** before running it.
