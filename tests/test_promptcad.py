"""Output contract tests. Set FREECADCMD to include the native edit test."""
import json
import os
from pathlib import Path
import subprocess

import pytest

from promptcad import build


@pytest.fixture
def runner(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "find_freecadcmd", lambda: "freecadcmd")
    monkeypatch.setattr(build, "render_png", lambda *args: None)

    def run(*, code=0, report=True, passed=True, missing=None, override=None):
        def process(argv, *, env, **kwargs):
            folder = Path(env["PROMPTCAD_OUT"])
            assert folder != tmp_path
            assert not (folder / "demo.result.json").exists()
            if report:
                data = {"name": "demo", "PASS": passed, "valid_solid": passed,
                        "underconstrained_sketches": [], "recompute_errors": []}
                for key, ext in [("step", "step"), ("stl", "stl"), ("fcstd", "FCStd")]:
                    dest = folder / f"demo.{ext}"
                    if key != missing:
                        dest.write_text("new " + key)
                    data[key] = str(dest)
                data.update(override or {})
                (folder / "demo.result.json").write_text(json.dumps(data))
            return subprocess.CompletedProcess(argv, code)

        monkeypatch.setattr(build.subprocess, "run", process)
        return build.run_macro("macro.py", "demo", tmp_path)

    return run


@pytest.mark.parametrize("options", [
    {"code": 1}, {"report": False}, {"missing": "fcstd"},
    {"override": {"name": "another_model"}}, {"override": {"PASS": "false"}},
    {"override": {"valid_solid": False}}, {"override": {"step": "other.step"}},
    {"override": {"recompute_errors": ["Invalid"]}},
    {"override": {"underconstrained_sketches": ["Sketch"]}},
])
def test_failed_rerun_cannot_pass_from_prior_results(tmp_path, runner, options):
    report = tmp_path / "demo.result.json"
    report.write_text('{"PASS":true}')
    model = tmp_path / "demo.step"
    model.write_text("original")
    with pytest.raises(RuntimeError):
        runner(**options)
    assert json.loads(report.read_text()) == {"PASS": True}
    assert model.read_text() == "original"
    assert not (tmp_path / ".demo.building").exists()


def test_published_paths_survive_and_rejected_geometry_has_no_exports(tmp_path, runner):
    report = runner()
    assert report["PASS"] and report["png"] is None
    assert json.loads((tmp_path / "demo.result.json").read_text()) == report
    for key in ("step", "stl", "fcstd"):
        path = Path(report[key])
        assert path.parent == tmp_path and path.read_text() == "new " + key
    invalid = runner(passed=False)
    assert not invalid["PASS"] and invalid["step"] is None
    assert json.loads((tmp_path / "demo.result.json").read_text()) == report


def test_failed_install_restores_previous_files(tmp_path, runner, monkeypatch):
    runner()
    expected = {p: p.read_bytes() for p in tmp_path.iterdir()}
    replace = Path.replace

    def fail_once(path, dest):
        if path.parent.name == ".demo.building" and path.name == "demo.stl":
            raise PermissionError("locked file")
        return replace(path, dest)

    monkeypatch.setattr(Path, "replace", fail_once)
    with pytest.raises(PermissionError, match="locked file"):
        runner()
    assert {p: p.read_bytes() for p in tmp_path.iterdir()} == expected


@pytest.mark.parametrize("ext", ["FCStd", "stl", "step"])
@pytest.mark.parametrize("previous_build", [False, True])
def test_successful_rerun_cannot_overwrite_edits(tmp_path, runner, ext, previous_build):
    if previous_build:
        runner()
    edited = tmp_path / f"demo.{ext}"
    edited.write_bytes(b"manual changes")
    expected = {p: p.read_bytes() for p in tmp_path.iterdir() if p.suffix != ".log"}
    with pytest.raises(FileExistsError, match="choose another --out"):
        runner()
    assert {p: p.read_bytes() for p in tmp_path.iterdir() if p.suffix != ".log"} == expected


def test_skipped_preview_retires_only_known_previews(tmp_path, runner, monkeypatch):
    png = tmp_path / "demo.png"
    png.write_bytes(b"unrelated")
    assert runner()["png"] is None
    assert png.read_bytes() == b"unrelated"

    def render(stl, dest):
        Path(dest).write_bytes(b"preview")
        return dest

    with monkeypatch.context() as patch:
        patch.setattr(build, "render_png", render)
        with pytest.raises(FileExistsError, match="preserving"):
            runner()
        assert png.read_bytes() == b"unrelated"
        png.unlink()
        assert runner()["png"] == str(png)
    assert png.read_bytes() == b"preview"
    assert runner()["png"] is None
    assert not png.exists()


def test_log_symlink_target_untouched(tmp_path, runner):
    original = tmp_path / "notes"
    original.write_text("keep")
    try:
        (tmp_path / "demo.freecad.log").symlink_to(original)
    except OSError:
        pytest.skip("symlink creation unavailable on this host")
    with pytest.raises(RuntimeError, match="log path"):
        runner()
    assert original.read_text() == "keep"


def test_other_run_retains_its_files(tmp_path, runner):
    active = tmp_path / ".demo.building"
    active.mkdir()
    (active / "demo.step").write_text("in progress")
    with pytest.raises(FileExistsError):
        runner()
    assert (active / "demo.step").read_text() == "in progress"


@pytest.mark.parametrize("name", ["", "..", "../elsewhere", r"..\outside", "D:outside"])
def test_output_name_must_be_a_single_component(tmp_path, name):
    with pytest.raises(ValueError):
        build.run_macro("macro.py", name, tmp_path)


@pytest.mark.skipif(not os.getenv("FREECADCMD"), reason="set FREECADCMD for native test")
def test_reopen_edit_and_preserve_mount(tmp_path):
    macro = str(Path(build.HERE) / "example_mount.py")
    report = build.run_macro(macro, "pi_mount", tmp_path)
    assert report["PASS"] and report["bbox"] == [68, 48, 24]
    model = Path(report["fcstd"])
    probe = tmp_path / "edit.py"
    probe.write_text(f"""
import sys
from pathlib import Path
import FreeCAD as App
sys.path.insert(0, {build.HERE!r})
from pdlib import measure_features
doc = App.openDocument({str(model)!r})
doc.Params.set("B1", "72")
doc.recompute()
assert all(o.isValid() for o in doc.Objects)
assert round(doc.Body.Shape.BoundBox.XLength, 3) == 72
holes = [h["x"] for h in measure_features(doc.Body.Tip) if h["r"] == 1.7]
assert holes == [-28, 28]
doc.save()
App.closeDocument(doc.Name)
Path({str(tmp_path / "verified")!r}).touch()
""", encoding="utf-8")
    subprocess.run([build.find_freecadcmd(), str(probe)], check=True, timeout=120)
    # FreeCAD can return zero even after a Python exception.
    assert (tmp_path / "verified").exists()
    edited = model.read_bytes()
    with pytest.raises(FileExistsError, match="preserving"):
        build.run_macro(macro, "pi_mount", tmp_path)
    assert model.read_bytes() == edited
