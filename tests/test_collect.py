import time
from types import SimpleNamespace

from note_semi_auto.collect import collect
from note_semi_auto.store import ItemStore


class FakeParsed(dict):
    def __init__(self, entries, bozo=False):
        super().__init__(bozo_exception="broken")
        self.entries = entries
        self.bozo = bozo


def entry(n):
    return {
        "link": f"https://example.com/{n}",
        "title": f"Title {n}",
        "summary": f"<p>Summary &amp; {n}</p>",
        "published_parsed": time.gmtime(1_700_000_000 + n),
    }


def test_collect_dedupes_and_limits(cfg):
    feeds = {
        "https://example.com/a.xml": FakeParsed([entry(1), entry(2), entry(3)]),
        "https://example.com/b.xml": FakeParsed([entry(2), entry(4)]),
    }
    added, errors = collect(cfg, parser=feeds.__getitem__)
    assert errors == []
    # Feed A は2件まで(1,2)、Feed B の 2 は重複なので 4 だけ
    assert [i.url for i in added] == ["https://example.com/1", "https://example.com/2", "https://example.com/4"]
    assert added[0].summary == "Summary & 1"

    again, _ = collect(cfg, parser=feeds.__getitem__)
    assert again == []
    assert len(ItemStore(cfg.store_path).load()) == 3


def test_one_broken_feed_does_not_stop_others(cfg):
    feeds = {
        "https://example.com/a.xml": FakeParsed([], bozo=True),
        "https://example.com/b.xml": FakeParsed([entry(9)]),
    }
    added, errors = collect(cfg, parser=feeds.__getitem__)
    assert len(added) == 1
    assert len(errors) == 1 and "Feed A" in errors[0]
