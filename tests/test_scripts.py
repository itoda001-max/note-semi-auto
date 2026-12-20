from pathlib import Path


def test_powershell_scripts_have_utf8_bom():
    # Windows PowerShell 5.1 は BOM のない UTF-8 を Shift_JIS として読み、日本語の文字列が化ける
    root = Path(__file__).resolve().parent.parent
    scripts = list((root / "scripts").rglob("*.ps1"))
    assert scripts
    for p in scripts:
        assert p.read_bytes().startswith(b"\xef\xbb\xbf"), p
