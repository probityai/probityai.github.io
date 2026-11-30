"""Which outside sources a generated page may name or link, read from data/naming.toml.

Every answer is closed by default: a repository, URL, record or filed run that the file does not
list is not named. The renderers use this to leave such items off a page and to count what they
left out; the data files themselves keep every source.
"""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMING = ROOT / "data" / "naming.toml"
OWN_OWNERS = frozenset({"probityai", "probityai-archive"})
GITHUB = re.compile(r"^https://github\.com/([^/]+)/([^/#?]+)")


class NamingError(ValueError):
    """The naming file is malformed."""


@dataclass(frozen=True)
class Naming:
    repos: frozenset[str]
    prefixes: tuple[str, ...]
    records: frozenset[str]
    filed_runs: frozenset[str]

    def repo(self, name: str) -> bool:
        """True when the page may name the GitHub repository owner/name."""
        owner = name.split("/", 1)[0]
        return owner in OWN_OWNERS or name in self.repos

    def url(self, url: str) -> bool:
        """True when the page may link the URL: a listed repository, or a listed URL prefix."""
        m = GITHUB.match(url)
        if m:
            return self.repo(f"{m.group(1)}/{m.group(2).removesuffix('.git')}")
        return any(url.startswith(p) for p in self.prefixes)

    def record(self, record_id: str) -> bool:
        return record_id in self.records

    def filed_run(self, run_id: str) -> bool:
        return run_id in self.filed_runs


def parse(data: dict) -> Naming:
    """Validate the naming data: every entry carries its axis, and nothing is listed twice."""
    def entries(key: str, field: str) -> list[str]:
        out = []
        for e in data.get(key, []):
            if not isinstance(e.get(field), str) or not e[field] or not isinstance(e.get("axis"), str) or not e["axis"]:
                raise NamingError(f"every [[{key}]] needs a nonempty {field} and axis: {e!r}")
            out.append(e[field])
        if len(out) != len(set(out)):
            raise NamingError(f"[[{key}]] lists an entry twice")
        return out

    def named(key: str) -> list[str]:
        values = data.get(key, {}).get("named")
        if not isinstance(values, list) or not all(isinstance(v, str) and v for v in values):
            raise NamingError(f"[{key}] needs a list of nonempty strings in `named`")
        if len(values) != len(set(values)):
            raise NamingError(f"[{key}] names an entry twice")
        return values

    repos = entries("repo", "name")
    if any(r.count("/") != 1 for r in repos):
        raise NamingError("a [[repo]] name must be owner/name")
    prefixes = entries("url", "prefix")
    if any(not p.startswith(("https://", "http://")) or p.startswith("https://github.com/") for p in prefixes):
        raise NamingError("a [[url]] prefix must be an http(s) URL outside github.com; list repositories as [[repo]]")
    return Naming(frozenset(repos), tuple(prefixes), frozenset(named("records")), frozenset(named("filed_runs")))


def load(path: Path = NAMING) -> Naming:
    return parse(tomllib.loads(path.read_text(encoding="utf-8")))
