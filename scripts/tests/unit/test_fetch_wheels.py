import importlib.util
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[3]


def load_fetch_deps():
    spec = importlib.util.spec_from_file_location(
        "fetch_deps_under_test_wheels",
        ROOT / "scripts/fetch_deps.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


fetch_deps = load_fetch_deps()


def _dest_dir_from_cmd(cmd):
    return Path(cmd[cmd.index("--dest") + 1])


def _platform_from_cmd(cmd):
    return cmd[cmd.index("--platform") + 1]


def _py_version_from_cmd(cmd):
    return cmd[cmd.index("--python-version") + 1]


def _wheel_filename(mod_name, mod_version, py_ver, plat):
    py_tag = f"cp{py_ver.replace('.', '')}"
    return f"{mod_name}-{mod_version}-{py_tag}-{py_tag}-{plat}.whl"


def fake_successful_pip_download(cmd, capture_output, text):
    """Simulate `pip download` succeeding by dropping one wheel into --dest."""
    dest = _dest_dir_from_cmd(cmd)
    plat = _platform_from_cmd(cmd)
    py_ver = _py_version_from_cmd(cmd)
    pkg_spec = cmd[-1]
    mod_name, mod_version = pkg_spec.split("==")

    whl_name = _wheel_filename(mod_name, mod_version, py_ver, plat)
    (dest / whl_name).write_bytes(b"fake wheel contents")

    return subprocess.CompletedProcess(cmd, returncode=0, stdout="", stderr="")


def test_fetch_one_wheel_moves_intact_whl_into_wheels_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_deps.subprocess, "run", fake_successful_pip_download)

    wheels_dir = tmp_path / "wheels"
    wheels_dir.mkdir()

    fetch_deps._fetch_one_wheel("pyproj", "3.7.2", "3.11", "macosx_11_0_arm64", wheels_dir)

    produced = list(wheels_dir.glob("*.whl"))
    assert len(produced) == 1
    assert produced[0].read_bytes() == b"fake wheel contents"


def test_fetch_one_wheel_raises_when_platform_constrained_download_fails(monkeypatch, tmp_path):
    def fake_failing_pip_download(cmd, capture_output, text):
        return subprocess.CompletedProcess(cmd, returncode=1, stdout="", stderr="No matching distribution found")

    monkeypatch.setattr(fetch_deps.subprocess, "run", fake_failing_pip_download)

    wheels_dir = tmp_path / "wheels"
    wheels_dir.mkdir()

    with pytest.raises(fetch_deps.WheelFetchError) as exc_info:
        fetch_deps._fetch_one_wheel("pyproj", "3.7.2", "3.11", "macosx_11_0_arm64", wheels_dir)

    message = str(exc_info.value)
    assert "pyproj" in message
    assert "3.7.2" in message
    assert "3.11" in message
    assert "macosx_11_0_arm64" in message


def _manifest(modules, versions, platforms):
    return {
        "tools": {},
        "python_modules": modules,
        "python": {"versions": versions, "platforms": platforms},
    }


def test_fetch_python_modules_writes_one_wheel_per_declared_combination(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_deps.subprocess, "run", fake_successful_pip_download)

    modules = [{"name": "lxml", "version": "6.0.2"}, {"name": "pyproj", "version": "3.7.2"}]
    versions = ["3.11", "3.13"]
    platforms = ["win_amd64", "manylinux2014_x86_64", "macosx_11_0_x86_64", "macosx_11_0_arm64"]
    manifest = _manifest(modules, versions, platforms)

    fetch_deps.fetch_python_modules(manifest, str(tmp_path))

    wheels_dir = tmp_path / "wheels"
    produced = sorted(p.name for p in wheels_dir.glob("*.whl"))

    expected_count = len(modules) * len(versions) * len(platforms)
    assert len(produced) == expected_count
    assert len(produced) == len(set(produced))

    expected_names = {
        _wheel_filename(mod["name"], mod["version"], py_ver, plat)
        for mod in modules
        for py_ver in versions
        for plat in platforms
    }
    assert set(produced) == expected_names


def test_fetch_python_modules_fails_loudly_instead_of_falling_back(tmp_path, monkeypatch):
    failing_platform = "macosx_11_0_arm64"

    def fake_pip_download_one_platform_broken(cmd, capture_output, text):
        if _platform_from_cmd(cmd) == failing_platform:
            return subprocess.CompletedProcess(cmd, returncode=1, stdout="", stderr="No matching distribution found")
        return fake_successful_pip_download(cmd, capture_output, text)

    monkeypatch.setattr(fetch_deps.subprocess, "run", fake_pip_download_one_platform_broken)

    modules = [{"name": "pyproj", "version": "3.7.2"}]
    versions = ["3.11"]
    platforms = ["win_amd64", failing_platform]
    manifest = _manifest(modules, versions, platforms)

    with pytest.raises(fetch_deps.WheelFetchError) as exc_info:
        fetch_deps.fetch_python_modules(manifest, str(tmp_path))

    message = str(exc_info.value)
    assert "pyproj" in message
    assert failing_platform in message


def test_main_python_only_produces_expected_wheel_layout(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_deps.subprocess, "run", fake_successful_pip_download)

    manifest_path = tmp_path / "dependencies.yaml"
    manifest_path.write_text(
        "\n".join(
            [
                "tools: {}",
                "python_modules:",
                "  - name: lxml",
                '    version: "6.0.2"',
                "python:",
                "  versions:",
                '    - "3.11"',
                "  platforms:",
                "    - win_amd64",
                "    - macosx_11_0_arm64",
            ]
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        fetch_deps.sys,
        "argv",
        [
            "fetch_deps.py",
            "--manifest",
            "dependencies.yaml",
            "--output-dir",
            str(tmp_path),
            "--python-only",
        ],
    )

    fetch_deps.main()

    wheels_dir = tmp_path / "wheels"
    produced = sorted(p.name for p in wheels_dir.glob("*.whl"))
    assert produced == [
        _wheel_filename("lxml", "6.0.2", "3.11", "macosx_11_0_arm64"),
        _wheel_filename("lxml", "6.0.2", "3.11", "win_amd64"),
    ]
    assert not (tmp_path / "python_deps").exists()
