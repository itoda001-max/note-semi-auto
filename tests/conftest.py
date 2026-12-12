from pathlib import Path

import pytest

from note_semi_auto.config import load_config


@pytest.fixture
def cfg(tmp_path: Path):
    p = tmp_path / "config.toml"
    p.write_text(
        """
[[feeds]]
name = "Feed A"
url = "https://example.com/a.xml"

[[feeds]]
name = "Feed B"
url = "https://example.com/b.xml"

[collect]
max_items_per_feed = 2

[draft]
max_drafts_per_run = 2
""",
        encoding="utf-8",
    )
    return load_config(p)
