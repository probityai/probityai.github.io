"""Exercise the two sitemap outputs through the publishing commands, without network calls."""

from __future__ import annotations

import hashlib
import io
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import check_served, indexnow, sitemap

ROOT = Path(__file__).resolve().parents[1]
HOME = "https://probityai.org/"
TOOLS = HOME + "tools/"
ATLAS = "https://probityai.github.io/agent-evidence-atlas/start.html"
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
        self.legacy = self.tree / "sitemap.xml"
        self.org = self.tree / "sitemap-org.xml"
        self.changed = self.tree / "legacy.txt"
        self.org_changed = self.tree / "org.txt"

    def publish(self, day: str = "2026-12-28") -> None:
        """Run the production CLI with each host's change file."""
        args = [
            "--tree", str(self.tree), "--today", day,
            "--changed-out", str(self.changed), "--org-changed-out", str(self.org_changed),
        ]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(sitemap.main(args), 0)


class TestSiteDiscovery:
    """A hostname boundary must hold in discovery, readback and submission."""

    class TestPassingCases(PublishCase):
        def test_pages_and_change_lists_are_separate(self) -> None:
            self.publish()
            self.assertEqual(locations(self.org), {HOME: "2026-12-28", TOOLS: "2026-12-28"})
            self.assertEqual(locations(self.legacy), {ATLAS: "2026-12-28"})
            self.assertEqual(self.legacy.read_bytes(), (self.scoped / "sitemap.xml").read_bytes())
            self.assertEqual(self.changed.read_text().splitlines(), [ATLAS])
            self.assertEqual(self.org_changed.read_text().splitlines(), [HOME, TOOLS])

        def test_only_tools_changes_its_date(self) -> None:
            self.publish()
            before = self.legacy.read_bytes()
            self.publish("2026-12-29")
            self.assertEqual(self.org_changed.read_text(), "")
            with (self.tree / "tools/index.html").open("a") as page:
                page.write("<!-- revised -->")
            self.publish("2026-12-30")
            self.assertEqual(self.legacy.read_bytes(), before)
            self.assertEqual(self.changed.read_text(), "")
            self.assertEqual(self.org_changed.read_text().splitlines(), [TOOLS])
            self.assertEqual(locations(self.org), {HOME: "2026-12-28", TOOLS: "2026-12-30"})

        def test_map_is_advertised_and_served_on_its_own_origin(self) -> None:
            self.publish()
            url = HOME + self.org.name
            self.assertIn("Sitemap: " + url, (ROOT / "robots.txt").read_text().splitlines())
            self.assertIn(f"]({url})", (ROOT / "llms.txt").read_text())
            digest = hashlib.sha256(self.org.read_bytes()).hexdigest()
            self.assertIn((self.org.name, url + "?sync=abc", digest), check_served.targets(self.tree, "abc"))

        def test_both_canonical_routes_and_file_urls_verify_the_same_bytes(self) -> None:
            targets = check_served.targets(self.tree, "abc")
            for rel, url in (("index.html", HOME), ("tools/index.html", TOOLS)):
                body = (self.tree / rel).read_bytes()
                digest = hashlib.sha256(body).hexdigest()
                self.assertIn((rel, f"{check_served.HOST}/{rel}?sync=abc", digest), targets)
                direct = (f"org:{rel}", url + "?sync=abc", digest)
                self.assertIn(direct, targets)
                with patch.object(check_served, "fetch", return_value=(200, body, url)) as fetch:
                    self.assertIsNone(check_served.check(direct))
                    fetch.assert_called_once_with(url + "?sync=abc")

        def test_submission_proves_each_key_separately(self) -> None:
            self.publish()
            for host, change_file, urls in (
                ("probityai.org", self.org_changed, [HOME, TOOLS]),
                ("probityai.github.io", self.changed, [ATLAS]),
            ):
                args = ["--key", KEY, "--host", host, "--urls-file", str(change_file)]
                with patch.object(indexnow, "prove_key") as prove, patch.object(indexnow, "submit") as submit:
                    submit.return_value = []
                    self.assertEqual(indexnow.main(args), 0)
                    prove.assert_called_once_with(host, KEY)
                    submit.assert_called_once_with(host, KEY, urls)

    class TestFailingCases(PublishCase):
        def test_stale_bytes_on_a_canonical_route_fail_readback(self) -> None:
            targets = check_served.targets(self.tree, "")
            direct = next(row for row in targets if row[1] == TOOLS)
            stale = b"old directory"
            with patch.object(check_served, "fetch", return_value=(200, stale, TOOLS)):
                want = f"FAIL {direct[0]}: served sha256 {hashlib.sha256(stale).hexdigest()} at {TOOLS}, published {direct[2]}"
                self.assertEqual(check_served.check(direct), want)

        def test_excludes_outside_and_misplaced_canonicals(self) -> None:
            for number, url in enumerate((HOME, TOOLS, "https://w3id.org/agent-evidence/")):
                (self.tree / f"other{number}.html").write_text(f'<link rel="canonical" href="{url}">')
            (self.tree / "tools/index.html").write_text('<link rel="canonical" href="https://probityai.org.invalid/tools/">')
            self.publish()
            self.assertEqual(self.org_changed.read_text().splitlines(), [HOME])
            self.assertEqual(self.changed.read_text().splitlines(), [ATLAS])

        def test_removal_and_noindex_retire_the_old_map(self) -> None:
            self.publish()
            (self.tree / "tools/index.html").unlink()
            with (self.tree / "index.html").open("a") as page:
                page.write('<meta name="robots" content="noindex">')
            self.publish()
            self.assertFalse(self.org.exists())
            self.assertEqual(self.org_changed.read_text(), "")
            self.assertEqual(set(sitemap.read_ledger(self.tree / sitemap.LEDGER)), {"agent-evidence-atlas/start.html"})

        def test_mixed_file_stops_before_network_access(self) -> None:
            self.org_changed.write_text(HOME + "\n" + ATLAS + "\n")
            args = ["--key", KEY, "--host", "probityai.org", "--urls-file", str(self.org_changed)]
            with patch.object(indexnow, "prove_key") as prove, patch.object(indexnow, "submit") as submit:
                with redirect_stdout(io.StringIO()) as log:
                    self.assertEqual(indexnow.main(args), 1)
                self.assertEqual(log.getvalue().strip(), f"FAIL 1 URLs are outside https://probityai.org/, first: {ATLAS}")
                prove.assert_not_called()
                submit.assert_not_called()


def load_tests(loader: unittest.TestLoader, tests: unittest.TestSuite, pattern: str | None) -> unittest.TestSuite:
    """Expose the nested cases to the repository's standard-library CI runner."""
    for group in (TestSiteDiscovery.TestPassingCases, TestSiteDiscovery.TestFailingCases):
        tests.addTests(loader.loadTestsFromTestCase(group))
    return tests
