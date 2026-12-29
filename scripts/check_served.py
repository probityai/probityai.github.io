#!/usr/bin/env python3
"""Check that GitHub Pages serves every published file with the bytes we published.

Reads a tree laid out the way the pages-live branch is (the default is a checkout of
pages-live) and, for each root document and file in the served directories, fetches
https://probityai.github.io/<path> and compares its SHA-256 with the file's. The custom
domain gets a direct check of its own sitemap and both public directory URLs. It also
follows every persistent identifier under https://w3id.org/agent-evidence/ that the
w3id rules map to a page in agent-evidence/, and requires the redirect to land on the
same bytes. Outside adopters and signed records carry these URLs, so a page that moves
or changes without a new publish is a break, not a cosmetic difference.

Prints one line per failure and a final "N of M" line; exits 1 when any URL failed.

    python3 scripts/check_served.py --tree <pages-live checkout> [--sync <token>] [--repo <owner/repo>]

With --repo and --sync, the byte comparison starts only after the Pages build for the commit
named by --sync reports "built". Pages serves the old bytes until that build finishes, so a
comparison made at the moment of the push reports a race, not a defect. A build that errors,
or one that does not finish within --build-deadline seconds, fails with its own message.
"""

from __future__ import annotations

import argparse
import collections.abc
import concurrent.futures
import hashlib
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

DESCRIPTION = "Check that GitHub Pages serves every published file with the bytes we published."
HOST = "https://probityai.github.io"
ORG_SITEMAP = "sitemap-org.xml"
ORG_HOST = "https://probityai.org"
ORG_ROUTES = {"index.html": "/", "tools/index.html": "/tools/"}
W3ID = "https://w3id.org/agent-evidence"
# .well-known holds the signed AI Catalog and the did:web document its signatures name; a served
# copy that differs from the signed bytes would fail every consumer's check, so it is read back too.
SERVED_DIRS = ("agent-evidence-atlas", "agent-evidence", ".well-known", "tools")
# Root files search engines and answer engines fetch: crawl rules, the sitemap and its ledger, the
# agent guide, and the IndexNow key file (a 32-hex-digit name), which must serve its own key.
ROOT_FILES = ("index.html", "robots.txt", "sitemap.xml", ORG_SITEMAP, "sitemap-ledger.json", "llms.txt")
ROOT_KEY_FILE = re.compile(r"^[0-9a-f]{32}\.txt$")
TRIES = 4
API = "https://api.github.com"
BUILD_DEADLINE = 600.0
BUILD_POLL = 10.0


class BuildError(Exception):
    """The Pages build did not finish for the commit we pushed."""


class BuildErrored(BuildError):
    """The Pages build for the commit ended in the errored state."""


def latest_build(repo: str) -> dict:
    """The body of GET /repos/{repo}/pages/builds/latest; raises BuildError when unreadable."""
    headers = {"User-Agent": "probityai-served-check", "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        req = urllib.request.Request(f"{API}/repos/{repo}/pages/builds/latest", headers=headers)
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as err:
        raise BuildError(f"could not read the Pages build status: {err}") from err


def wait_for_build(
    commit: str,
    read: collections.abc.Callable[[], dict],
    sleep: collections.abc.Callable[[float], None] = time.sleep,
    clock: collections.abc.Callable[[], float] = time.monotonic,
    deadline: float = BUILD_DEADLINE,
    poll: float = BUILD_POLL,
) -> None:
    """Return once the latest Pages build is "built" for commit; raise BuildError otherwise.

    A latest build for another commit, or one still queued or building, means keep waiting.
    An "errored" build for this commit raises BuildErrored at once. A transient read failure
    counts as "not yet" until the deadline.
    """
    end = clock() + deadline
    state = "no build seen"
    while True:
        try:
            build = read()
            state = f"status {build.get('status')} for commit {str(build.get('commit'))[:12]}"
            if build.get("commit") == commit:
                if build.get("status") == "built":
                    return
                if build.get("status") == "errored":
                    message = (build.get("error") or {}).get("message")
                    raise BuildErrored(f"Pages build errored for {commit}: {message}")
        except BuildErrored:
            raise
        except BuildError as err:
            state = str(err)
        if clock() >= end:
            raise BuildError(
                f"Pages build did not finish for {commit} within {deadline:.0f} s (last seen: {state})"
            )
        sleep(poll)


DEPLOY_WORKFLOW = "pages-build-deployment"


def deploys_in_flight(repo: str) -> list[dict]:
    """GitHub's own Pages deploy runs that are queued or in progress; raises BuildError when unreadable."""
    headers = {"User-Agent": "probityai-served-check", "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    runs: list[dict] = []
    for status in ("queued", "in_progress"):
        url = f"{API}/repos/{repo}/actions/runs?status={status}&per_page=100"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as resp:
                runs += json.loads(resp.read()).get("workflow_runs", [])
        except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as err:
            raise BuildError(f"could not read the workflow runs: {err}") from err
    return [r for r in runs if r.get("name") == DEPLOY_WORKFLOW]


def wait_for_idle(
    read: collections.abc.Callable[[], list[dict]],
    sleep: collections.abc.Callable[[float], None] = time.sleep,
    clock: collections.abc.Callable[[], float] = time.monotonic,
    deadline: float = BUILD_DEADLINE,
    poll: float = BUILD_POLL,
) -> None:
    """Return once no Pages deploy is queued or running; raise BuildError at the deadline.

    Pages refuses a deploy while another is in progress, so a push to the served branch waits here
    first. An unreadable run list counts as "not yet", never as idle.
    """
    end = clock() + deadline
    state = "nothing read"
    while True:
        try:
            runs = read()
            if not runs:
                return
            state = ", ".join(f"run {r.get('id')} {r.get('status')}" for r in runs)
        except BuildError as err:
            state = str(err)
        if clock() >= end:
            raise BuildError(f"a Pages deploy was still in flight after {deadline:.0f} s ({state})")
        sleep(poll)


def fetch(url: str) -> tuple[int, bytes, str]:
    """Return (status, body, final URL) after redirects; status 0 means no answer."""
    last: tuple[int, bytes, str] = (0, b"", url)
    for attempt in range(TRIES):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "probityai-served-check"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.status, resp.read(), resp.geturl()
        except urllib.error.HTTPError as err:
            last = (err.code, b"", url)
            if err.code == 404:
                return last
        except (urllib.error.URLError, TimeoutError, ConnectionError) as err:
            last = (0, str(err).encode(), url)
        time.sleep(2 * (attempt + 1))
    return last


def targets(tree: pathlib.Path, sync: str) -> list[tuple[str, str, str]]:
    """(label, url, expected sha256) for every served file and every w3id identifier."""
    out: list[tuple[str, str, str]] = []
    suffix = f"?sync={sync}" if sync else ""
    for path in sorted(tree.iterdir()):
        if path.is_file() and (path.name in ROOT_FILES or ROOT_KEY_FILE.match(path.name)):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            host = ORG_HOST if path.name == ORG_SITEMAP else HOST
            out.append((path.name, f"{host}/{path.name}{suffix}", digest))
    for top in SERVED_DIRS:
        for path in sorted((tree / top).rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(tree).as_posix()
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            out.append((rel, f"{HOST}/{rel}{suffix}", digest))
            # The w3id rules map predicate/v1/<name>, vocab/v1/<term>, the two indexes,
            # the root and the registry YAML files onto agent-evidence/.
            if top == "agent-evidence":
                ident = rel[len("agent-evidence/"):]
                if ident.endswith("index.html"):
                    ident = ident[: -len("index.html")].rstrip("/")
                    out.append((f"w3id:{ident or '/'}", f"{W3ID}/{ident}", digest))
                elif ident.startswith("vocab/v1/registry/") and ident.endswith(".yaml"):
                    out.append((f"w3id:{ident}", f"{W3ID}/{ident}", digest))
    # Check the actual public links in addition to the corresponding file URLs.
    direct = [
        (f"org:{rel}", f"{ORG_HOST}{ORG_ROUTES[rel]}{suffix}", digest)
        for rel, _, digest in out
        if rel in ORG_ROUTES
    ]
    return out + direct


def check(target: tuple[str, str, str]) -> str | None:
    label, url, want = target
    status, body, final = fetch(url)
    if status != 200:
        return f"FAIL {label}: HTTP {status or 'no answer'} from {url}"
    got = hashlib.sha256(body).hexdigest()
    if got != want:
        return f"FAIL {label}: served sha256 {got} at {final}, published {want}"
    return None


def idle_main(repo: str, deadline: float) -> int:
    """--wait-idle: exit 0 once no Pages deploy of repo is queued or running, else 1."""
    if not repo:
        print("FAIL --wait-idle needs --repo")
        return 1
    try:
        wait_for_idle(lambda: deploys_in_flight(repo), deadline=deadline)
    except BuildError as err:
        print(f"FAIL {err}")
        return 1
    print("no Pages deploy in flight")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("--tree", type=pathlib.Path)
    parser.add_argument("--wait-idle", action="store_true",
                        help="only wait until no Pages deploy of --repo is queued or running")
    parser.add_argument("--sync", default="", help="cache-busting query value")
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--repo", default="", help="owner/repo whose Pages build to wait for")
    parser.add_argument("--build-deadline", type=float, default=BUILD_DEADLINE)
    args = parser.parse_args()
    if args.wait_idle:
        return idle_main(args.repo, args.build_deadline)
    if args.tree is None:
        print("FAIL --tree is required")
        return 1
    if args.repo:
        if not args.sync:
            print("FAIL --repo needs --sync, the pushed commit whose Pages build to wait for")
            return 1
        try:
            wait_for_build(args.sync, lambda: latest_build(args.repo), deadline=args.build_deadline)
        except BuildError as err:
            print(f"FAIL {err}")
            return 1
    for top in SERVED_DIRS:
        if not (args.tree / top).is_dir():
            print(f"FAIL the tree has no {top}/ directory; nothing was checked")
            return 1
    todo = targets(args.tree, args.sync)
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        failures = [r for r in pool.map(check, todo) if r]
    for line in sorted(failures):
        print(line)
    w3id = sum(1 for t in todo if t[0].startswith("w3id:"))
    print(f"{len(todo) - len(failures)} of {len(todo)} URLs answer 200 with the published bytes "
          f"({len(todo) - w3id} Pages files, {w3id} w3id identifiers)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
