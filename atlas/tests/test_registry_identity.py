"""Keep exact release links and reviewed source pins distinct across registries."""

from __future__ import annotations

import json
import logging
import shutil
from collections.abc import Callable
from pathlib import Path
from urllib.parse import quote

import discovery
import pytest
from discoverability import catalog
from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parents[1]
BAD_NAME = "Distribution needs a released package identity"
BAD_VERSION = "Distribution needs an exact package version"
UNKNOWN = "Distribution needs a known registry, package and install anchor"


def refuse(operation: Callable[[], object], caplog: pytest.LogCaptureFixture, message: str) -> None:
    """Require one consistent diagnostic from the caller and the build log."""
    with caplog.at_level(logging.ERROR), pytest.raises(catalog.CatalogError) as caught:
        operation()
    assert str(caught.value) == message
    assert caplog.messages == [message]


def release(registry: str, name: str, version: str = "1.0.0") -> dict[str, str]:
    """Make one synthetic release with two independently controlled identities."""
    return {
        "component": "dsse",
        "repository": "repo-dsse",
        "artifact": "Envelope package",
        "kind": "registry-release",
        "version": version,
        "commit": "a" * 40,
        "read": "2026-12-01",
        "note": "Test fixture",
        "registry": registry,
        "package": name,
        "install_anchor": "quick-start",
    }


def versions(root: Path, *rows: dict[str, str]) -> list[dict[str, str]]:
    """Run the actual public catalog and version readers on a temporary ledger."""
    data = root / "data"
    data.mkdir()
    for source in ("atlas.toml", "catalog-sources.json"):
        shutil.copyfile(ROOT / "data" / source, data / source)
    catalog_data = catalog.load_catalog(ROOT / "data/catalog.json")
    item = next(entry for entry in catalog_data["components"] if entry["id"] == "dsse")
    item["packages"] = sorted({row["package"] for row in rows})
    public = catalog.public_projection(catalog_data)
    body = "".join(
        "[[component_release]]\n"
        + "".join(f"{key} = {json.dumps(value)}\n" for key, value in row.items())
        for row in rows
    )
    (data / "versions.toml").write_text(body, encoding="utf-8")
    return discovery.component_versions(public, root)


class TestRegistryLinks:
    class TestPassingCases:
        @given(
            name=st.from_regex(r"[a-z][a-z0-9_-]{0,10}", fullmatch=True),
            major=st.integers(min_value=0, max_value=100),
            scoped=st.booleans(),
        )
        @settings(max_examples=50, derandomize=True, deadline=None)
        def test_npm_escapes_only_the_single_parameter_route(
            self, name: str, major: int, scoped: bool
        ) -> None:
            package = f"@probityai/{name}" if scoped else name
            version = f"{major}.0.1-rc.1+build.5"
            row = release("npm", package, version)
            discovery.check_component_version_fields(row)
            links = discovery.registry_links(row)
            pinned = quote(version, safe="")
            assert links == {
                "registry": f"https://www.npmjs.com/package/{package}/v/{pinned}",
                "current": f"https://www.npmjs.com/package/{package}",
                "download": f"https://registry.npmjs.org/{package}/-/{name}-{pinned}.tgz",
                "statistics": "https://api.npmjs.org/downloads/point/last-month/"
                + quote(package, safe="@"),
                "version_badge": f"https://img.shields.io/npm/v/{package}?label=npm",
                "download_badge": f"https://img.shields.io/npm/dm/{package}?label=npm%20monthly",
            }

        @pytest.mark.parametrize(
            ("registry", "package", "version"),
            [
                ("pypi", "sample.tool", "1.0.0rc2.post1.dev3"),
                ("crates", "a_crate", "1.0.0-alpha.1+macos.02"),
                ("npm", "jcs-admit", "0.1.1"),
                ("npm", "@probityai/dsse", "0.1.0"),
                ("npm", "@p/" + "x" * 211, "0.0.0"),
            ],
        )
        def test_retains_exact_release(self, registry: str, package: str, version: str) -> None:
            row = release(registry, package, version)
            discovery.check_component_version_fields(row)
            links = discovery.registry_links(row)
            assert quote(version, safe="") in links["download"]
            assert quote(version, safe="") in links["registry"]
            assert version not in links["version_badge"]

    class TestFailingCases:
        @pytest.mark.parametrize(
            "name",
            [
                "", "@", "@scope", "@/name", "@s/", "@s/@name", "@s/../x", "@s/a/b",
                "@s//a", "@s/%2F", "@s/.hidden", "@s/_x", "scope/pkg", "Pack", "@S/x",
                "@s/π", "node_modules", "favicon.ico", "name?query", "name#v1",
                "@p/" + "a" * 212, "a\nb", "name ", "@s/ghp_public",
            ],
        )
        def test_rejects_bad_npm_name(self, name: str, caplog: pytest.LogCaptureFixture) -> None:
            refuse(lambda: discovery.registry_links(release("npm", name)), caplog, BAD_NAME)

        @pytest.mark.parametrize(
            ("registry", "name"),
            [("pypi", "@s/name"), ("pypi", "trailing."), ("crates", "a.b"), ("crates", "1x")],
        )
        def test_registry_specific_names(
            self, registry: str, name: str, caplog: pytest.LogCaptureFixture
        ) -> None:
            refuse(lambda: discovery.registry_links(release(registry, name)), caplog, BAD_NAME)

        @pytest.mark.parametrize("registry", ["npm", "crates"])
        @pytest.mark.parametrize(
            "version",
            [
                "1.0.0-", "1.0.0+", "1.0.0-.", "1.0.0-01", "1.0.0-rc..1", "1.0.0+foo+bar",
                "1.0.0rc1", "v1.2.3", "latest", "1.2", "1.2.3/extra", "01.2.3", "0.0.1\n",
                "1.2.3+..", "1.2.3#p", "1.2.3?next", "1.2.3-rc.00", "1.2.3+foo.",
            ],
        )
        def test_rejects_inexact_semver(
            self, registry: str, version: str, caplog: pytest.LogCaptureFixture
        ) -> None:
            row = release(registry, "dsse", version)
            refuse(lambda: discovery.registry_links(row), caplog, BAD_VERSION)

        @pytest.mark.parametrize("version", ["1.0.0+private", "1.0.0-dev", "1.0.0rc", "1.2.3..."])
        def test_rejects_noncanonical_public_pypi(
            self, version: str, caplog: pytest.LogCaptureFixture
        ) -> None:
            row = release("pypi", "dsse", version)
            refuse(lambda: discovery.registry_links(row), caplog, BAD_VERSION)

        @pytest.mark.parametrize("registry", ["NPM", "crates.io", "unrelated", ""])
        def test_unknown_registry_never_falls_back(
            self, registry: str, caplog: pytest.LogCaptureFixture
        ) -> None:
            refuse(lambda: discovery.registry_links(release(registry, "dsse")), caplog, UNKNOWN)


class TestComponentVersions:
    class TestPassingCases:
        def test_same_capability_multiple_channels(self, tmp_path: Path) -> None:
            inputs = [
                release("npm", "@probityai/dsse"),
                release("npm", "@other/dsse"),
                release("crates", "dsse"),
                release("npm", "dsse"),
                release("pypi", "dsse"),
            ]
            first = tmp_path / "forward"
            second = tmp_path / "reverse"
            first.mkdir()
            second.mkdir()
            rows = versions(first, *inputs)
            assert rows == versions(second, *reversed(inputs))
            assert [discovery.artifact_id(row) for row in rows] == sorted(
                ("dsse", row["registry"], row["package"]) for row in inputs
            )
            assert len({row["url"] for row in rows}) == len(inputs)
            assert all(row["commit"] == "a" * 40 for row in rows)

    class TestFailingCases:
        @pytest.mark.parametrize(
            ("registry", "first", "second"),
            [("npm", "@scope/dsse", "@scope/dsse"), ("pypi", "a._b", "a-b"), ("crates", "a_b", "a-b")],
        )
        def test_label_and_version_cannot_disguise_a_duplicate(
            self, registry: str, first: str, second: str, tmp_path: Path,
            caplog: pytest.LogCaptureFixture,
        ) -> None:
            initial = release(registry, first)
            duplicate = {**release(registry, second, "2.0.0"), "artifact": "Renamed"}
            refuse(
                lambda: versions(tmp_path, initial, duplicate),
                caplog,
                "Component version artifact is repeated",
            )

        def test_context_does_not_exempt_unsafe_scope(
            self, tmp_path: Path, caplog: pytest.LogCaptureFixture
        ) -> None:
            refuse(
                lambda: versions(tmp_path, release("npm", "@s/../p")),
                caplog,
                "Invalid scoped npm package in public catalog",
            )

        def test_scope_exception_does_not_affect_general_text(
            self, caplog: pytest.LogCaptureFixture
        ) -> None:
            refuse(
                lambda: catalog.check_public_text("@s/name"),
                caplog,
                "Public text must be plain ASCII without embedded links",
            )
