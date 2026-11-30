"""Pin the closed-by-default naming rule the generated pages apply to outside sources."""
from __future__ import annotations

import tomllib
from pathlib import Path

import naming
import pytest

ROOT = Path(__file__).resolve().parent.parent


def data(**changes: object) -> dict:
    base = {
        "repo": [{"name": "big-org/big-tool", "axis": "organisation project, 9,000 stars"}],
        "url": [{"prefix": "https://standards.example.org/", "axis": "recognised body"}],
        "records": {"named": ["listed-record"]},
        "filed_runs": {"named": ["listed-run"]},
    }
    base.update(changes)
    return base


class TestPassingCases:
    def test_listed_and_own_repositories_are_named(self) -> None:
        rule = naming.parse(data())
        assert rule.repo("big-org/big-tool")
        assert rule.repo("probityai/agent-evidence-vectors")
        assert rule.repo("probityai-archive/agent-evidence-observer")

    def test_urls_follow_the_repository_and_prefix_lists(self) -> None:
        rule = naming.parse(data())
        assert rule.url("https://github.com/big-org/big-tool/blob/0123abc/README.md")
        assert rule.url("https://github.com/big-org/big-tool.git")
        assert rule.url("https://standards.example.org/rfc/1.txt")

    def test_listed_records_and_runs_are_named(self) -> None:
        rule = naming.parse(data())
        assert rule.record("listed-record")
        assert rule.filed_run("listed-run")

    def test_committed_file_loads(self) -> None:
        rule = naming.load()
        listed = tomllib.loads((ROOT / "data/naming.toml").read_text(encoding="utf-8"))
        assert all(rule.repo(r["name"]) for r in listed["repo"])
        assert all(rule.record(r) for r in listed["records"]["named"])


class TestFailingCases:
    @pytest.mark.parametrize("url", [
        "https://github.com/small-owner/small-tool/blob/0123abc/README.md",
        "https://github.com/big-org/other-tool",
        "https://elsewhere.example.org/page",
        "https://standards.example.org.attacker.example/page",
    ])
    def test_an_unlisted_source_is_not_named(self, url: str) -> None:
        assert not naming.parse(data()).url(url)

    def test_unlisted_records_and_runs_are_not_named(self) -> None:
        rule = naming.parse(data())
        assert not rule.record("other-record")
        assert not rule.filed_run("other-run")
        assert not rule.repo("small-owner/small-tool")

    @pytest.mark.parametrize("changes", [
        {"repo": [{"name": "big-org/big-tool"}]},
        {"repo": [{"name": "", "axis": "x"}]},
        {"repo": [{"name": "no-slash", "axis": "x"}]},
        {"repo": [{"name": "a/b", "axis": "x"}, {"name": "a/b", "axis": "y"}]},
        {"url": [{"prefix": "https://github.com/big-org/", "axis": "x"}]},
        {"url": [{"prefix": "ftp://example.org/", "axis": "x"}]},
        {"records": {}},
        {"records": {"named": ["a", "a"]}},
        {"filed_runs": {"named": [""]}},
    ])
    def test_malformed_naming_data_is_refused(self, changes: dict) -> None:
        with pytest.raises(naming.NamingError):
            naming.parse(data(**changes))
