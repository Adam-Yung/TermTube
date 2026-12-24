"""check-mirror-fresh.py, check-features.py, check-expiry.py, check-growth.py and check-doc-size.py."""
import unittest

from support import GateCase

MIRROR = "check-mirror-fresh.py"
FEATURES = "check-features.py"
EXPIRY = "check-expiry.py"
SIZE = "check-doc-size.py"
GROWTH = "check-growth.py"
LOG = "docs/growth-log.md"
DECISIONS = "check-decisions.py"
WHY = "only a constant changed, the mirror describes the flow"


class Mirrors(GateCase):
    def setUp(self):
        super().setUp()
        self.write("src/a.py", "X = 1\n")
        self.write("docs/code/src/a.py.md", "# a\n")
        self.commit()

    def test_unchanged_tree_passes(self):
        self.assertPasses(MIRROR)

    def test_a_changed_source_with_a_stale_mirror_fails(self):
        self.write("src/a.py", "X = 2\n")
        self.assertFails(MIRROR, "src/a.py: changed but docs/code/src/a.py.md is not")

    def test_a_changed_mirror_passes(self):
        self.write("src/a.py", "X = 2\n")
        self.write("docs/code/src/a.py.md", "# a, two\n")
        self.assertPasses(MIRROR)

    def test_a_stamp_without_a_reason_is_refused_and_a_bare_one_does_not_count(self):
        self.write("src/a.py", "X = 2\n")
        self.assertCannotRun(MIRROR, "--why needs a reason", args=("--stamp", "src/a.py"))
        self.assertCannotRun(MIRROR, "--why needs a reason", args=("--stamp", "src/a.py", "--why", "still fine"))
        self.assertPasses(MIRROR, "--stamp", "src/a.py", "--why", WHY)
        stamped = (self.root / "docs/code/src/a.py.md").read_text()
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "stamp")
        self.write("src/a.py", "X = 3\n")
        self.write("docs/code/src/a.py.md", stamped.replace(f" {WHY}", ""))
        self.git("add", "docs")
        self.git("commit", "-q", "-m", "bare")
        self.assertFails(MIRROR, "src/a.py: changed")

    def test_a_short_source_is_judged_only_when_it_has_a_mirror(self):
        self.write(".framework.json", '{"mirrors": {"sources": ["src/*"], "min_lines": 5}}')
        self.write("src/short.py", "Y = 1\n")
        self.assertPasses(MIRROR)
        self.write("src/a.py", "X = 2\n")
        self.assertFails(MIRROR, "src/a.py: changed")
        self.write("src/long.py", "Y = 1\n" * 5)
        self.assertFails(MIRROR, "no mirror docs/code/src/long.py.md")

    def test_a_stamp_covers_one_version_only(self):
        self.write("src/a.py", "X = 2\n")
        self.assertPasses(MIRROR, "--stamp", "src/a.py", "--why", WHY)
        self.git("add", "docs")
        self.git("commit", "-q", "-m", "stamp")
        self.assertPasses(MIRROR)
        self.write("src/a.py", "X = 3\n")
        self.assertFails(MIRROR, "src/a.py")

    def test_a_repo_with_no_commit_is_judged_in_full(self):
        fresh = self.root / "fresh"
        fresh.mkdir()
        self.root = fresh
        self.git("init", "-q")
        self.write("src/a.py", "X = 1\n")
        self.assertFails(MIRROR, "no mirror docs/code/src/a.py.md")
        self.write("src/b.py", "\n" * 301)
        self.assertFails(GROWTH, "+302 net source lines")

    def test_a_new_source_without_a_mirror_fails(self):
        self.write("src/b.py", "Y = 1\n")
        self.assertFails(MIRROR, "no mirror docs/code/src/b.py.md")

    def test_the_framework_mirror_list_decides_what_needs_one(self):
        self.write(".framework.json", '{"mirrors": {"sources": ["src/*"], "exclude": ["src/gen*"]}}')
        self.write("tool.py", "Y = 1\n")
        self.write("src/gen.py", "Y = 1\n")
        self.assertPasses(MIRROR)


class Features(GateCase):
    PAGE = "# Core\n\n> State: built\n> Serves: `fast`\n> Owns: `src/core`\n"
    INDEX = "| Objective | State | Page |\n|---|---|---|\n| `fast` | built | `core.md` |\n"
    RULES = "\n## Rules that must hold\n\n| Rule | Test |\n|---|---|\n"

    def setUp(self):
        super().setUp()
        self.write("docs/brief.md", "# Brief\n\n## Objectives\n\n| Id | What |\n|---|---|\n| `fast` | speed |\n")
        self.write("docs/features/README.md", self.INDEX)
        self.write("docs/features/core.md", self.PAGE)
        self.write("src/core/a.py", "X = 1\n")

    def test_every_source_claimed_passes(self):
        self.assertPasses(FEATURES)

    def test_an_unclaimed_source_fails_and_is_listed(self):
        self.write("src/extra/b.py", "Y = 1\n")
        self.assertFails(FEATURES, "src/extra/b.py: owned by no feature page")
        self.assertIn("src/extra/b.py", self.assertPasses(FEATURES, "--list-unowned"))

    def test_an_unknown_objective_fails(self):
        self.write("docs/features/core.md", self.PAGE.replace("`fast`", "`slow`"))
        self.assertFails(FEATURES, "unknown objective `slow`")

    def test_catch_all_globs_fail(self):
        for glob in ("**", "*", "src", "src/**", "src/**/*.py", "src/*/**", "src/*.py"):
            self.write("docs/features/core.md", self.PAGE.replace("src/core", glob))
            self.assertFails(FEATURES, f"Owns `{glob}` is a catch-all")

    def test_a_glob_matching_nothing_and_a_missing_index_line_fail(self):
        self.write("docs/features/core.md", self.PAGE.replace("`src/core`", "`src/core`, `src/gone`"))
        self.write("docs/features/README.md", "# Features\n")
        self.assertFails(FEATURES, "`src/gone` matches nothing", "does not list core.md")

    def test_a_page_without_a_state_fails(self):
        self.write("docs/features/core.md", self.PAGE.replace("> State: built\n", ""))
        self.assertFails(FEATURES, "no `> State: built` or `> State: partial` line")

    def test_an_index_that_disagrees_with_the_page_fails(self):
        self.write("docs/brief.md", "# Brief\n\n## Objectives\n\n| Id | What |\n|---|---|\n| `fast` | speed |\n| `safe` | safety |\n")
        self.write("docs/features/README.md", self.INDEX.replace("| `fast` | built |", "| `safe` | partial |"))
        self.assertFails(FEATURES, "core.md says partial, the page says built", "core.md is under `safe`")
        self.write("docs/features/README.md", self.INDEX + self.INDEX.splitlines()[-1] + "\n| `fast` | built | `gone.md` |\n")
        self.assertFails(FEATURES, "lists core.md 2 times", "lists gone.md, which is not a page")

    def test_a_rule_that_names_a_test_that_does_not_exist_fails(self):
        self.write("tests/test_core.py", "def test_core_is_fast():\n    pass\n")
        self.write("docs/features/core.md", self.PAGE + self.RULES + "| It is fast. | `test_core_is_fast` |\n")
        self.assertPasses(FEATURES)
        self.write("docs/features/core.md", self.PAGE + self.RULES + "| It is fast. | `test_core_is_quick` |\n")
        self.assertFails(FEATURES, "names `test_core_is_quick`, which is not a test")

    def test_rules_that_are_not_a_table_fail(self):
        self.write("docs/features/core.md", self.PAGE + "\n## Rules that must hold\n\n- It is fast.\n")
        self.assertFails(FEATURES, '"Rules that must hold" must be a table')

    def test_a_rule_with_no_test_fails_until_it_is_in_the_baseline_and_a_second_one_fails_again(self):
        self.write("docs/features/core.md", self.PAGE + self.RULES + "| It is fast. | none yet |\n")
        self.assertFails(FEATURES, "untested-rule: docs/features/core.md: 1 (baseline 0)", "no test proves: It is fast.")
        self.assertPasses(FEATURES, "--init")
        self.assertPasses(FEATURES)
        self.write("docs/features/core.md", self.PAGE + self.RULES + "| It is fast. | none yet |\n| It is safe. | none yet |\n")
        self.assertFails(FEATURES, "untested-rule: docs/features/core.md: 2 (baseline 1)")

    def test_no_objectives_table_cannot_run(self):
        self.write("docs/brief.md", "# Brief\n")
        self.assertCannotRun(FEATURES, "no `## Objectives` table")


class Expiry(GateCase):
    def setUp(self):
        super().setUp()
        self.write("docs/plans/2026-01-01-product-HLD.md", "\n")
        self.write("docs/plans/2026-01-02-HANDOFF.md", "\n")
        for day in range(3, 8):
            self.write(f"docs/plans/2026-01-0{day}-PLAN.md", "\n")
        self.write("spikes/idea/README.md", "Kept because: it explains a decision.\n")

    def test_clean_tree_passes(self):
        self.assertPasses(EXPIRY)

    def test_a_second_handoff_fails(self):
        self.write("docs/plans/2026-01-09-HANDOFF.md", "\n")
        self.assertFails(EXPIRY, "2 handoff files")

    def test_a_sixth_dated_plan_fails(self):
        self.write("docs/plans/2026-01-08-PLAN.md", "\n")
        self.assertFails(EXPIRY, "6 dated plan files")

    def test_a_spike_without_a_reason_fails(self):
        self.write("spikes/other/a.py", "\n")
        self.assertFails(EXPIRY, "spikes/other")


class DocSize(GateCase):
    INDEX = "docs/features/README.md"

    def test_the_cap_passes_and_one_byte_over_fails(self):
        self.write("docs/status.md", "x" * 12288)
        self.assertPasses(SIZE)
        self.write("docs/status.md", "x" * 12289)
        self.assertFails(SIZE, "docs/status.md")

    def test_a_cap_given_for_one_file_leaves_the_others_in_force(self):
        self.configure(doc_bytes={"docs/todo.md": 99999})
        self.write("AGENTS.md", "x" * 8193)
        self.assertFails(SIZE, "AGENTS.md: 8193 bytes")

    def test_agents_file_over_its_cap_fails(self):
        self.write("AGENTS.md", "x" * 8193)
        self.assertFails(SIZE, "AGENTS.md: 8193 bytes, over the 8192 byte cap")

    def test_a_status_that_does_not_change_with_the_feature_index_fails(self):
        self.write("docs/status.md", "# Status\n\nAs of 2999-01-01.\n")
        self.write(self.INDEX, "one\n")
        self.commit()
        self.assertPasses(SIZE)
        self.write(self.INDEX, "two\n")
        self.assertFails(SIZE, "docs/features/README.md changes and the status does not")

    def test_a_status_older_than_the_feature_index_fails(self):
        self.write("docs/status.md", "# Status\n\nAs of 2001-01-01.\n")
        self.write(self.INDEX, "one\n")
        self.commit()
        self.assertFails(SIZE, "docs/status.md: says 2001-01-01", "bring the status up to date")


class Decisions(GateCase):
    PATH = "docs/decisions/topic.md"
    ENTRIES = "## 2026-01-01: first\n\n" + "x" * 300 + "\n\n## 2026-02-01: second\n\ntext\n"

    def setUp(self):
        super().setUp()
        self.configure(caps={"decision_digest_bytes": 200})

    def digest(self, through, rule="- Keys rotate daily (2026-01-01)"):
        return f"# Topic\n\n## Current rules\n\nDigest through {through}.\n\n{rule}\n\n"

    def test_a_short_log_needs_no_digest(self):
        self.write(self.PATH, "# Topic\n\n## 2026-01-01: first\n\ntext\n")
        self.assertPasses(DECISIONS)

    def test_a_long_log_without_current_rules_first_fails(self):
        self.write(self.PATH, "# Topic\n\n" + self.ENTRIES)
        self.assertFails(DECISIONS, 'its first section must be "## Current rules"')

    def test_a_current_digest_passes(self):
        self.write(self.PATH, self.digest("2026-02-01") + self.ENTRIES)
        self.assertPasses(DECISIONS)

    def test_a_digest_older_than_an_entry_or_without_dates_fails(self):
        self.write(self.PATH, self.digest("2026-01-15") + self.ENTRIES)
        self.assertFails(DECISIONS, "entries of 2026-02-01 are newer than the digest (2026-01-15)")
        self.write(self.PATH, self.digest("2026-02-01", "- Keys rotate daily") + self.ENTRIES)
        self.assertFails(DECISIONS, "does not end with its entry's date in brackets")
        self.write(self.PATH, self.digest("2026-02-01").replace("Digest through 2026-02-01.", "") + self.ENTRIES)
        self.assertFails(DECISIONS, "needs a line `Digest through YYYY-MM-DD.`")


class Growth(GateCase):
    def setUp(self):
        super().setUp()
        self.write(LOG, "# Growth log\n\n- 2026-01-01 +900: an old reason\n")
        self.write("src/a.py", "".join(f"A{n} = {n}\n" for n in range(400)))
        self.commit()

    def grow(self, lines, path="src/b.py"):
        self.write(path, "\n" * lines)

    def test_small_change_passes(self):
        self.grow(300)
        self.assertPasses(GROWTH)

    def test_large_change_without_a_new_log_line_fails(self):
        self.grow(301)
        self.assertFails(GROWTH, "+301 net source lines")

    def test_a_new_log_line_that_names_a_feature_page_passes(self):
        self.grow(301)
        self.write("docs/features/sync.md", "# Sync\n")
        with (self.root / LOG).open("a") as log:
            log.write("- 2026-02-02 +301 (sync): a new gate\n")
        self.assertPasses(GROWTH)

    def test_a_new_log_line_without_a_real_feature_page_fails(self):
        self.grow(301)
        with (self.root / LOG).open("a") as log:
            log.write("- 2026-02-02 +301: a new gate\n")
        self.assertFails(GROWTH, "a new line names no feature page")
        self.write(LOG, "# Growth log\n\n- 2026-01-01 +900: an old reason\n- 2026-02-02 +301 (nothing): why\n")
        self.assertFails(GROWTH, "`nothing` is not a feature page")

    def test_a_logged_number_below_the_measured_growth_fails(self):
        self.configure(gates=["growth"])
        self.grow(900)
        with (self.root / LOG).open("a") as log:
            log.write("- 2026-02-02 +1: trust me\n")
        self.assertFails(GROWTH, "+900 net source lines")

    def test_without_the_features_gate_a_plain_line_is_enough(self):
        self.configure(gates=["growth"])
        self.grow(301)
        with (self.root / LOG).open("a") as log:
            log.write("- 2026-02-02 +301: a new gate\n")
        self.assertPasses(GROWTH)

    def test_tests_and_docs_do_not_count(self):
        self.grow(500, "tests/t.py")
        self.grow(500, "docs/notes.py")
        self.assertPasses(GROWTH)

    def test_a_deleted_source_offsets_new_lines(self):
        (self.root / "src/a.py").unlink()
        self.grow(500)
        self.assertPasses(GROWTH)

    def test_a_staged_rename_adds_nothing(self):
        self.git("mv", "src/a.py", "src/moved.py")
        self.assertIn("(+0 lines)", self.assertPasses(GROWTH))


if __name__ == "__main__":
    unittest.main()
