"""Exercise the sitemaps through the publishing commands, without network calls."""

from __future__ import annotations

import hashlib
import io
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from html import unescape
from pathlib import Path
from unittest.mock import patch

from scripts import check_served, indexnow, sitemap

ROOT = Path(__file__).resolve().parents[1]
HOME = "https://probityai.org/"
TOOLS = HOME + "tools/"
ATLAS = HOME + "agent-evidence-atlas/start.html"
KEY = "0123456789abcdef0123456789abcdef"


def locations(path: Path) -> dict[str, str | None]:
    """Read the generated XML as a crawler would, including its namespace."""
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    return {row.findtext(ns + "loc"): row.findtext(ns + "lastmod") for row in ET.parse(path).getroot()}


class PublishCase(unittest.TestCase):
    """Prepare a small combined tree with the two actual public entry pages."""

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tree = Path(temp.name)
        for rel in ("index.html", "tools/index.html"):
            path = self.tree / rel
            path.parent.mkdir(exist_ok=True)
            path.write_bytes((ROOT / rel).read_bytes())
        self.scoped = self.tree / "agent-evidence-atlas"
        self.scoped.mkdir()
        (self.scoped / "start.html").write_text(f'<link rel="canonical" href="{ATLAS}">')
        self.map = self.tree / "sitemap.xml"
        self.changed = self.tree / "changed.txt"

    def publish(self, day: str = "2026-12-28") -> None:
        """Run the production CLI with its change file."""
        args = ["--tree", str(self.tree), "--today", day, "--changed-out", str(self.changed)]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(sitemap.main(args), 0)


class TestSiteDiscovery:
    """One host must hold in discovery, readback and submission."""

    class TestPassingCases(PublishCase):
        def test_every_page_is_listed_on_one_host(self) -> None:
            self.publish()
            day = "2026-12-28"
            self.assertEqual(locations(self.map), {HOME: day, TOOLS: day, ATLAS: day})
            self.assertEqual(locations(self.scoped / "sitemap.xml"), {ATLAS: day})
            self.assertEqual(set(self.changed.read_text().splitlines()), {HOME, TOOLS, ATLAS})

        def test_only_tools_changes_its_date(self) -> None:
            self.publish()
            scoped = (self.scoped / "sitemap.xml").read_bytes()
            self.publish("2026-12-29")
            self.assertEqual(self.changed.read_text(), "")
            with (self.tree / "tools/index.html").open("a") as page:
                page.write("<!-- revised -->")
            self.publish("2026-12-30")
            self.assertEqual((self.scoped / "sitemap.xml").read_bytes(), scoped)
            self.assertEqual(self.changed.read_text().splitlines(), [TOOLS])
            old = "2026-12-28"
            self.assertEqual(locations(self.map), {HOME: old, TOOLS: "2026-12-30", ATLAS: old})

        def test_map_is_advertised_and_served(self) -> None:
            self.publish()
            url = HOME + self.map.name
            self.assertIn("Sitemap: " + url, (ROOT / "robots.txt").read_text().splitlines())
            digest = hashlib.sha256(self.map.read_bytes()).hexdigest()
            self.assertIn((self.map.name, url + "?sync=abc", digest), check_served.targets(self.tree, "abc"))

        def test_directory_is_linked_from_the_front_page_and_the_agent_guide(self) -> None:
            self.assertIn(f'href="{TOOLS}"', (ROOT / "index.html").read_text())
            self.assertIn(f"]({TOOLS})", (ROOT / "llms.txt").read_text())

        def test_effects_install_requires_the_shared_journal_guard(self) -> None:
            """An existing 0.2.2 installation must not satisfy the copyable command."""
            page = unescape((ROOT / "index.html").read_text(encoding="utf-8"))
            cards = [part for part in page.split("</li>") if "packages/probity-effects/" in part]
            self.assertEqual(len(cards), 1)
            self.assertIn('>pip install "probity-effects>=0.3.0"</code>', cards[0])
            self.assertIn("same local journal file", cards[0])

        def test_routes_and_file_urls_verify_the_same_bytes(self) -> None:
            targets = check_served.targets(self.tree, "abc")
            for rel, url in (("index.html", HOME), ("tools/index.html", TOOLS)):
                body = (self.tree / rel).read_bytes()
                digest = hashlib.sha256(body).hexdigest()
                self.assertIn((rel, f"{check_served.HOST}/{rel}?sync=abc", digest), targets)
                direct = (f"route:{rel}", url + "?sync=abc", digest)
                self.assertIn(direct, targets)
                with patch.object(check_served, "fetch", return_value=(200, body, url)) as fetch:
                    self.assertIsNone(check_served.check(direct))
                    fetch.assert_called_once_with(url + "?sync=abc")

        def test_submission_uses_the_one_host(self) -> None:
            self.publish()
            args = ["--key", KEY, "--urls-file", str(self.changed)]
            with patch.object(indexnow, "prove_key") as prove, patch.object(indexnow, "submit") as submit:
                submit.return_value = []
                self.assertEqual(indexnow.main(args), 0)
                prove.assert_called_once_with("probityai.org", KEY)
                self.assertEqual(set(submit.call_args.args[2]), {HOME, TOOLS, ATLAS})

    class TestFailingCases(PublishCase):
        def test_stale_bytes_on_a_route_fail_readback(self) -> None:
            targets = check_served.targets(self.tree, "")
            direct = next(row for row in targets if row[1] == TOOLS)
            stale = b"old directory"
            with patch.object(check_served, "fetch", return_value=(200, stale, TOOLS)):
                want = f"FAIL {direct[0]}: served sha256 {hashlib.sha256(stale).hexdigest()} at {TOOLS}, published {direct[2]}"
                self.assertEqual(check_served.check(direct), want)

        def test_excludes_pages_that_name_another_host(self) -> None:
            for number, url in enumerate(("https://w3id.org/agent-evidence/", "https://probityai.github.io/old/")):
                (self.tree / f"other{number}.html").write_text(f'<link rel="canonical" href="{url}">')
            (self.tree / "tools/index.html").write_text('<link rel="canonical" href="https://probityai.org.invalid/tools/">')
            self.publish()
            self.assertEqual(set(self.changed.read_text().splitlines()), {HOME, ATLAS})

        def test_removed_and_noindex_pages_leave_the_map(self) -> None:
            self.publish()
            (self.tree / "tools/index.html").unlink()
            with (self.tree / "index.html").open("a") as page:
                page.write('<meta name="robots" content="noindex">')
            self.publish()
            self.assertEqual(set(locations(self.map)), {ATLAS})
            self.assertEqual(set(sitemap.read_ledger(self.tree / sitemap.LEDGER)), {"agent-evidence-atlas/start.html"})

        def test_mixed_file_stops_before_network_access(self) -> None:
            old = "https://probityai.github.io/old/"
            self.changed.write_text(HOME + "\n" + old + "\n")
            args = ["--key", KEY, "--urls-file", str(self.changed)]
            with patch.object(indexnow, "prove_key") as prove, patch.object(indexnow, "submit") as submit:
                with redirect_stdout(io.StringIO()) as log:
                    self.assertEqual(indexnow.main(args), 1)
                self.assertEqual(log.getvalue().strip(), f"FAIL 1 URLs are outside https://probityai.org/, first: {old}")
                prove.assert_not_called()
                submit.assert_not_called()


def load_tests(loader: unittest.TestLoader, tests: unittest.TestSuite, pattern: str | None) -> unittest.TestSuite:
    """Expose the nested cases to the repository's standard-library CI runner."""
    for group in (TestSiteDiscovery.TestPassingCases, TestSiteDiscovery.TestFailingCases):
        tests.addTests(loader.loadTestsFromTestCase(group))
    return tests
