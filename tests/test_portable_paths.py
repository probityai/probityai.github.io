"""Tests for scripts/check_portable_paths.py: every tracked text file reads the same on any machine.

The rules are tested on built strings (so this file holds no finding of its own), then the whole tracked tree is
checked, which is what keeps a retained record or a recipe naming one machine's paths out of the site.
"""

import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("check_portable_paths", ROOT / "scripts" / "check_portable_paths.py")
cpp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cpp)

HOME = "/" + "home/"
RAW = "_" + "raw/"


def labels(text):
    return [label for _, _, label in cpp.findings("f.json", text)]


class Rules(unittest.TestCase):
    def test_a_named_home_directory_is_refused(self):
        self.assertEqual(labels('"' + HOME + 'alice/work/job/.venv/bin/python"'), ["home directory of a named user"])
        self.assertEqual(labels("cd /" + "Users/bob/src"), ["home directory of a named user"])

    def test_json_escaped_slashes_are_read_too(self):
        self.assertEqual(labels('"\\/home\\/alice\\/x"'), ["home directory of a named user"])

    def test_the_hosted_runner_home_passes(self):
        self.assertEqual(labels(HOME + "runner/work/repo/repo/file.py"), [])
        self.assertEqual(labels("file://" + HOME + "runner/work/_temp/x"), [])

    def test_a_relative_workdir_passes(self):
        self.assertEqual(labels('"<workdir>/.venv/bin/python"'), [])

    def test_cluster_capture_and_notes_paths_are_refused(self):
        self.assertEqual(labels("/" + "blue/group/user/run"), ["cluster storage path"])
        self.assertEqual(labels('"source": "execution/' + RAW + 'job/steps.json"'), ["local capture folder"])
        self.assertEqual(labels("see research" + "/1234 notes"), ["unpublished working-notes path"])

    def test_words_that_only_look_alike_pass(self):
        self.assertEqual(labels("raw/ bytes, draw_raw/x, /bluebird/, research/12, homepage/"), [])

    def test_an_operator_sentence_is_refused_and_the_name_alone_passes(self):
        self.assertEqual(
            labels("Two implementations operated " + "by Probity."),
            ["sentence naming an operator of this organisation"],
        )
        self.assertEqual(labels("The probityai organisation and probity-verify."), [])

    def test_each_line_is_reported_once_per_rule(self):
        found = cpp.findings("f", "x " + HOME + "a/1 " + HOME + "b/2\nok\n" + RAW)
        self.assertEqual(found, [("f", 1, "home directory of a named user"), ("f", 3, "local capture folder")])


class Tree(unittest.TestCase):
    def test_a_planted_file_fails_the_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q", tmp], check=True)
            (pathlib.Path(tmp) / "a.md").write_text("ok\n" + HOME + "carol/x\n", encoding="utf-8")
            (pathlib.Path(tmp) / "b.bin").write_bytes(b"\xff\xfe" + HOME.encode() + b"dave/")
            subprocess.run(["git", "-C", tmp, "add", "a.md", "b.bin"], check=True)
            proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "check_portable_paths.py"), tmp],
                capture_output=True, text=True,
            )
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stdout, "a.md:2: home directory of a named user\n")

    def test_an_unreadable_tree_is_not_a_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(cpp.main([tmp]), 2)

    def test_every_tracked_file_is_portable(self):
        self.assertEqual(cpp.check_tree(ROOT), [])


if __name__ == "__main__":
    unittest.main()
