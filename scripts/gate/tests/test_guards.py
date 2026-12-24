"""check-gate-changes.py and check-tests-kept.py: only the owner loosens the gate, and no invariant test is lost."""
import json
import subprocess
import unittest

from support import GateCase

CHANGES = "check-gate-changes.py"
KEPT = "check-tests-kept.py"
LOG = "docs/decisions/gates.md"
REPLACED = "scripts/gate/baselines/replaced-tests.json"
SINCE = "scripts/gate/baselines/tests-kept-since"


class GateChanges(GateCase):
    GUARDED = ("scripts/verify.sh", ".framework.json", "app/.swiftlint.yml", "web/eslint.config.mjs")

    def setUp(self):
        super().setUp()
        self.configure()
        for path in self.GUARDED:
            self.write(path, "{}\n")
        self.write(LOG, "# Log\n\n## 2026-01-01: old\n\n**Decided (owner):** `scripts/verify.sh` runs the tests.\n")
        self.commit()

    def entry(self, text):
        self.write(LOG, (self.root / LOG).read_text() + f"\n## 2026-01-02: a step\n\n{text}\n")

    def test_an_unchanged_gate_and_other_edits_pass(self):
        self.write("scripts/gate/check-new.py", "x = 1\n")
        self.assertPasses(CHANGES)

    def test_a_changed_step_list_config_or_lint_config_fails(self):
        for path in self.GUARDED:
            self.write(path, '{"a": 1}\n')
        self.write("probe/clippy.toml", "new\n")
        self.assertFails(CHANGES, *(f"{path}: changed" for path in self.GUARDED), "probe/clippy.toml: changed")

    def test_the_gates_own_config_and_the_replaced_tests_list_are_guarded(self):
        self.configure(caps={"file_lines": 4000})
        self.write(REPLACED, "{}\n")
        self.assertFails(CHANGES, ".deslop.json: changed", f"{REPLACED}: changed")

    def test_a_deleted_lint_config_fails(self):
        (self.root / "app/.swiftlint.yml").unlink()
        self.assertFails(CHANGES, "app/.swiftlint.yml: changed")

    def test_an_old_entry_does_not_cover_a_new_change(self):
        self.write("scripts/verify.sh", "two\n")
        self.assertFails(CHANGES, "scripts/verify.sh: changed", "Decided (owner)")

    def test_an_entry_that_names_only_a_longer_path_or_has_no_mark_does_not_allow_it(self):
        self.write("scripts/verify.sh", "two\n")
        self.entry("**Decided (owner):** `docs/code/scripts/verify.sh.md` and scripts/verify.sh change.")
        self.assertFails(CHANGES, "scripts/verify.sh: changed")
        self.entry("The agent decided `scripts/verify.sh` gains a step.")
        self.assertFails(CHANGES, "scripts/verify.sh: changed")

    def test_a_new_owner_entry_that_names_the_path_allows_that_path_only(self):
        self.write("scripts/verify.sh", "two\n")
        self.entry("**Decided (owner):** `scripts/verify.sh` gains a step.")
        self.assertPasses(CHANGES)
        self.write(".framework.json", '{"a": 1}\n')
        self.assertFails(CHANGES, ".framework.json: changed")

    def test_the_usual_spellings_of_a_lint_config_are_guarded(self):
        names = (".ruff.toml", "app/.swiftlint.yaml", ".clippy.toml", "setup.cfg", ".cargo/config.toml", ".flake8")
        for path in names:
            self.write(path, "x\n")
        self.assertFails(CHANGES, *(f"{path}: changed" for path in names))

    def test_an_exclude_does_not_unguard_the_gates_own_files(self):
        self.write(".deslop.json", json.dumps({"exclude": ["scripts", "*.json"]}))
        self.commit()
        self.write("scripts/verify.sh", "two\n")
        self.write(".framework.json", '{"a": 1}\n')
        self.assertFails(CHANGES, "scripts/verify.sh: changed", ".framework.json: changed")

    def test_extra_guarded_globs_from_the_config(self):
        self.write(".deslop.json", json.dumps({"guarded": ["scripts/gate/lint"]}))
        self.write("scripts/gate/lint/limits.json", "{}\n")
        self.commit()
        self.write("scripts/gate/lint/limits.json", '{"a": 1}\n')
        self.assertFails(CHANGES, "scripts/gate/lint/limits.json: changed")


class TestsKept(GateCase):
    OLD = "def test_security_invariant_a_stranger_never_reads():\n    pass\n\n\ndef test_plain():\n    pass\n"

    def setUp(self):
        super().setUp()
        self.configure()
        self.write("tests/test_a.py", self.OLD)
        self.commit()

    def tag(self):
        done = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.root, capture_output=True, text=True, check=True)
        self.write(SINCE, done.stdout)

    def test_without_the_file_nothing_is_compared_and_the_file_is_guarded(self):
        self.write("tests/test_a.py", "")
        self.assertPasses(KEPT)
        self.tag()
        self.assertFails(CHANGES, f"{SINCE}: changed")
        self.commit()
        (self.root / SINCE).unlink()
        self.assertFails(CHANGES, f"{SINCE}: changed")

    def test_a_file_that_names_no_commit_cannot_run(self):
        self.write(SINCE, "0000000000000000000000000000000000000000\n")
        self.assertCannotRun(KEPT, "is not a commit of this repository")

    def test_a_commented_out_invariant_is_gone(self):
        self.tag()
        self.write("tests/test_a.py", "#" + self.OLD)
        self.assertFails(KEPT, "test_security_invariant_a_stranger_never_reads: an invariant test is gone")

    def test_a_removed_plain_test_and_a_moved_invariant_pass(self):
        self.tag()
        (self.root / "tests/test_a.py").unlink()
        self.write("tests/test_b.py", "def test_security_invariant_a_stranger_never_reads():\n    pass\n")
        self.assertPasses(KEPT)

    def test_a_removed_invariant_fails_until_its_replacement_exists_and_is_named(self):
        self.tag()
        self.write("tests/test_a.py", "def test_security_invariant_nobody_reads():\n    pass\n")
        self.assertFails(KEPT, "test_security_invariant_a_stranger_never_reads: an invariant test is gone since")
        self.write(REPLACED, json.dumps({"test_security_invariant_a_stranger_never_reads": "test_plain"}))
        self.assertFails(KEPT, "`test_plain` in scripts/gate/baselines/replaced-tests.json is not an existing invariant test")
        self.write(REPLACED, json.dumps({"test_security_invariant_a_stranger_never_reads": "test_security_invariant_nobody_reads"}))
        self.assertPasses(KEPT)

    def test_null_records_an_invariant_deleted_with_its_code(self):
        self.tag()
        self.write("tests/test_a.py", "")
        self.write(REPLACED, json.dumps({"test_security_invariant_a_stranger_never_reads": None}))
        self.assertPasses(KEPT)

    def test_one_of_two_same_named_tests_cannot_vanish(self):
        self.write("tests/test_b.py", "def test_security_invariant_a_stranger_never_reads():\n    pass\n")
        self.commit()
        self.tag()
        (self.root / "tests/test_b.py").unlink()
        self.assertFails(KEPT, "test_security_invariant_a_stranger_never_reads")

    def test_the_pattern_comes_from_the_config(self):
        self.write(".deslop.json", json.dumps({"invariant_pattern": "^test_plain$"}))
        self.tag()
        self.write("tests/test_a.py", "")
        out = self.assertFails(KEPT, "test_plain: an invariant test is gone")
        self.assertNotIn("stranger", out)


if __name__ == "__main__":
    unittest.main()
