# BSS Extension Template

Copy this folder to create a new extension for Brightspace Study Sync:

- Bundled first-party extension: `extensions/<your-id>/`
- External user or community extension: `~/.brightspace-study-sync/extensions/<your-id>/`

The leading underscore in `_template` keeps this starter skipped during automatic discovery. Rename the folder and update `id`, `name`, `description`, and `author` in `extension.json`.

## Validate & Test

```bash
python scripts/extension_registry.py validate extensions/<your-id>
python -m unittest discover -s extensions/<your-id>/tests -v
```

## Workspace Contract

- Read `course_config.json` and `manifest.json` without editing `sources/` or `pages/`.
- Skip any item with `status == "excluded_assessment"`.
- Write generated study outputs under `notes/<your-id>/` so NotebookLM Sources stay clean.
- Use Python 3.10+ standard library only so end users never need `pip install`.
