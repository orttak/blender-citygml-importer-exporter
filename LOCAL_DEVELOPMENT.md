# Local Development

This file keeps local development setup notes and step-by-step project notes for this repository.

## macOS Blender Path

On this machine, Blender can be started directly from this executable:

```bash
/Applications/Blender.app/Contents/MacOS/Blender
```

For headless or test commands, use this full path instead of `blender`:

```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python scripts/tests/test_activate.py
```

Example with the add-on enabled.

For this local machine, Blender currently has the add-on installed as:

```text
blender_citygml_importer_exporter
```

So local test commands should use that module name:

```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --addons blender_citygml_importer_exporter --python scripts/tests/test_import.py -- --dir test_files
```

## Local Add-on Mapping

Blender currently sees this repository as an add-on module named:

```text
blender_citygml_importer_exporter
```

The actual repository folder is named:

```text
blender-citygml-importer-exporter
```

That name difference is expected. The important part is the module name Blender uses in its add-ons folder. On this machine, the installed add-on path is:

```text
/Users/hsadmin/Library/Application Support/Blender/5.0/scripts/addons/blender_citygml_importer_exporter/__init__.py
```

Do not create a second mapping just for testing unless a test explicitly requires the release module name `citygml_importer_exporter`. Prefer running local tests with the module name that is already installed in Blender.
