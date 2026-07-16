# Local Development

This file keeps local development setup notes and step-by-step project notes for this repository.

## The `blender` command

The commands below assume `blender` is on your `PATH`. On macOS it usually isn't, so either
use the full path in its place:

```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python scripts/tests/test_activate.py
```

or put it on your `PATH` once:

```bash
export PATH="/Applications/Blender.app/Contents/MacOS:$PATH"
```

## Installing locally as an extension

The add-on is a Blender extension: `blender_manifest.toml` declares its identity and its
`lxml`/`pyproj` wheels, and there is no `bl_info`. It therefore cannot be enabled from the
legacy `scripts/addons/` folder any more — Blender only reads the manifest, and only picks
the right wheel for your OS and Python version, on the extension install path.

Fetch the wheels once (they are gitignored and referenced by the manifest), then build and
install:

```bash
python scripts/fetch_deps.py --python-only
blender --command extension build --source-dir . --output-filepath /tmp/citygml.zip
blender --command extension install-file --repo user_default --enable /tmp/citygml.zip
```

Installed this way, Blender names the module:

```text
bl_ext.user_default.citygml_importer_exporter
```

## Running tests locally

The test helpers try that module name first, so no extra flags are normally needed:

```bash
blender --background --python scripts/tests/test_import.py -- --dir test_files
```

To point the tests at a differently-named install, set `ADDON_MODULE`:

```bash
ADDON_MODULE=my_local_module blender --background --python scripts/tests/test_activate.py
```
