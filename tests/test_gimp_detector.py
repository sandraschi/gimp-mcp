"""The server must start the GIMP program that opens no terminal windows."""

import pytest

from gimp_mcp.gimp_detector import GimpDetector


@pytest.mark.parametrize("found", ["gimp-3.exe", "gimp-console-3.exe"])
def test_console_program_is_preferred(found, tmp_path, monkeypatch):
    for name in ("gimp-3.exe", "gimp-console-3.exe"):
        (tmp_path / name).touch()
    detector = GimpDetector()
    detector.system = "windows"
    monkeypatch.setattr(detector, "_detect_windows", lambda: str(tmp_path / found))
    assert detector.detect_gimp_installation() == str(tmp_path / "gimp-console-3.exe")


def test_gimp_without_console_program_is_kept(tmp_path, monkeypatch):
    (tmp_path / "gimp-3.exe").touch()
    detector = GimpDetector()
    detector.system = "windows"
    monkeypatch.setattr(detector, "_detect_windows", lambda: str(tmp_path / "gimp-3.exe"))
    assert detector.detect_gimp_installation() == str(tmp_path / "gimp-3.exe")
    monkeypatch.setattr(detector, "_detect_windows", lambda: None)
    assert detector.detect_gimp_installation() is None
