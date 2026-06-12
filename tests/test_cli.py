# tests/test_cli.py
from pathlib import Path
from reshape.cli import main

FIX = Path(__file__).parent / "fixtures"


def test_cli_prints_verdict_and_succeeds(tmp_path, capsys):
    out = tmp_path / "plate.step"
    code = main([str(FIX / "plate.stl"), "-o", str(out)])
    assert code == 0
    assert out.exists()
    printed = capsys.readouterr().out.lower()
    assert "fidelity" in printed


def test_cli_strict_returns_zero_on_pass(tmp_path, capsys):
    out = tmp_path / "plate.step"
    code = main([str(FIX / "plate.stl"), "-o", str(out), "--strict"])
    assert code == 0
    assert out.exists()


def test_cli_report_flag_emits_json(tmp_path, capsys):
    out = tmp_path / "plate.step"
    code = main([str(FIX / "plate.stl"), "-o", str(out), "--report"])
    assert code == 0
    printed = capsys.readouterr().out
    assert '"verdict"' in printed
    assert '"score"' in printed


def test_cli_reports_mesh_fallback(tmp_path, capsys):
    out = tmp_path / "twisted.step"
    code = main([str(FIX / "twisted.stl"), "-o", str(out)])
    assert code == 0
    assert out.exists()
    printed = capsys.readouterr().out.lower()
    assert "mesh-fallback" in printed or "mesh fallback" in printed


def test_cli_no_fallback_exits_nonzero_on_failure(tmp_path):
    out = tmp_path / "twisted.step"
    code = main([str(FIX / "twisted.stl"), "-o", str(out), "--no-fallback"])
    assert code == 1
    assert not out.exists()
