"""Check how the conformance board names and links each implementation's source."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import gen_board
import pytest

ROOT = Path(__file__).resolve().parent.parent
PIN = "fc3c3c0789378d6902293ec9a5fac8911dce566a"


def row(**extra: object) -> dict:
    base = {
        "id": "example",
        "name": "Example",
        "repo": "example-org/example",
        "pin": PIN,
        "status": "not-runnable",
        "url_checked": f"https://github.com/example-org/example/tree/{PIN}",
        "reason": "No entry point.",
    }
    base.update(extra)
    return base


class TestSource:
    class TestPassingCases:
        def test_public_repository_links_github(self) -> None:
            name, pin = gen_board.source(row())
            assert name == "[Example](https://github.com/example-org/example)"
            assert pin == f"[`fc3c3c07`](https://github.com/example-org/example/commit/{PIN})"

        def test_removed_repository_links_only_the_archive(self) -> None:
            gone = {"read": "2026-11-29", "revision": f"swh:1:rev:{PIN}"}
            name, pin = gen_board.source(row(removed=gone))
            assert "github.com" not in name + pin
            assert "`example-org/example`" in name
            assert "not public on GitHub when read 2026-11-29" in name
            assert pin == (
                f"[`fc3c3c07`](https://archive.softwareheritage.org/swh:1:rev:{PIN})"
                " (Software Heritage)"
            )

    class TestFailingCases:
        def test_archive_of_another_commit_is_refused(self) -> None:
            gone = {"read": "2026-11-29", "revision": "swh:1:rev:" + "0" * 40}
            with pytest.raises(ValueError, match="must archive the pin"):
                gen_board.source(row(removed=gone))


class TestPage:
    def test_published_page_matches_the_data(self) -> None:
        board = tomllib.loads((ROOT / "data/board.toml").read_text(encoding="utf-8"))
        results = json.loads((ROOT / "data/board-results.json").read_text(encoding="utf-8"))
        assert gen_board.render(board, results) == (ROOT / "src/board.md").read_text(
            encoding="utf-8"
        )

    def test_no_removed_repository_is_linked_on_github(self) -> None:
        board = tomllib.loads((ROOT / "data/board.toml").read_text(encoding="utf-8"))
        results = json.loads((ROOT / "data/board-results.json").read_text(encoding="utf-8"))
        page = gen_board.render(board, results)
        removed = [i for i in board["implementation"] if "removed" in i]
        for item in removed:
            assert f"github.com/{item['repo']}" not in page


class TestNaming:
    @staticmethod
    def board() -> dict:
        meta = {"vectors_version": "0.0.1"}
        family = {"fam": {"title": "Fam", "corpus": "c", "target": "t", "vectors": 1, "what": "One value."}}
        scored = [row(id=i, name=i.upper(), repo=f"{i}-org/{i}", status="scored",
                      declared_scope="scope", run=[{"family": "fam"}]) for i in ("big", "small")]
        stuck = row(id="tiny", name="TINY", repo="tiny-org/tiny")
        held = row(id="quiet", name="QUIET", repo="quiet-org/quiet", status="held")
        return {"meta": meta, "family": family, "implementation": [*scored, stuck, held]}

    def test_only_listed_repositories_are_named_and_the_rest_counted(self) -> None:
        from naming import Naming

        rule = Naming(frozenset({"big-org/big"}), (), frozenset(), frozenset())
        page = gen_board.render(self.board(), {"generated": "2026-11-30", "results": []}, rule)
        assert "[BIG](https://github.com/big-org/big)" in page
        assert "A verdict is kept only when" in page
        for hidden in ("small-org", "SMALL", "tiny-org", "TINY", "quiet-org", "QUIET"):
            assert hidden not in page
        assert "1 implementation scored against the corpus is not named here" in page
        assert "1 implementation read and found not runnable is not named here" in page
        assert "1 implementation held out of the tables is not named here" in page

    def test_default_naming_is_the_committed_file(self) -> None:
        page = gen_board.render(self.board(), {"generated": "2026-11-30", "results": []})
        assert "big-org" not in page
        assert "A verdict is kept only when" not in page
        assert "2 implementations scored against the corpus are not named here" in page

    def test_page_text_claims_only_what_it_shows(self) -> None:
        """With no scored row named, no sentence promises a verdict, a run link or full coverage."""
        page = gen_board.render(self.board(), {"generated": "2026-11-30", "results": []})
        meta = next(line for line in page.splitlines() if line.startswith("description:"))
        for word in ("Pass, fail", "failing vectors", "the run that produced"):
            assert word not in meta
        assert "covers the field" not in page
        assert "tables above" not in page
        assert "appears here without anyone asking" not in page
        assert "an implementation the page does not name is counted in its section" in page

    def test_description_names_verdicts_only_when_a_scored_row_is_named(self) -> None:
        from naming import Naming

        rule = Naming(frozenset({"big-org/big"}), (), frozenset(), frozenset())
        page = gen_board.render(self.board(), {"generated": "2026-11-30", "results": []}, rule)
        meta = next(line for line in page.splitlines() if line.startswith("description:"))
        assert "Pass, fail or not runnable for each outside implementation this page names" in meta
        assert "the others are counted" in meta
