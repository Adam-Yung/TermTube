"""check-structure.py: the rules against cosmetic splits (a type in pieces, default closures, inline Rust tests)."""
import unittest

from support import GateCase, has

CHECK = "check-structure.py"
APP = "pkg/Sources/App"
BOX = f"{APP}/Gate/Box.swift"


def lines(count):
    return "".join(f"  let v{n} = {n}\n" for n in range(count))


@unittest.skipUnless(has("swiftlint"), "swiftlint not installed")
class TypeInPieces(GateCase):
    def setUp(self):
        super().setUp()
        self.configure()

    def test_a_type_with_a_conformance_extension_in_its_own_file_passes(self):
        self.write(BOX, "struct Box {\n  let a = 1\n}\n\nextension Box: Equatable {}\n")
        self.assertPasses(CHECK)

    def test_an_extension_in_another_file_fails_and_names_the_declaring_file(self):
        self.write(BOX, "final class Box {\n  let a = 1\n}\n")
        self.write(f"{APP}/Gate/Box+More.swift", "extension Box {\n  func more() {}\n}\n")
        self.write(f"{APP}/Gate/Box+Most.swift", "extension Box {\n  func most() {}\n}\n")
        self.assertFails(CHECK, f"swift:type-fanout: {BOX}::Box: 2 (baseline 0)", "Box+More.swift")

    def test_an_extension_of_a_system_type_or_of_another_targets_type_is_not_fanout(self):
        self.write(BOX, "struct Box {}\n")
        self.write(f"{APP}/Gate/Text.swift", "extension String {\n  var twice: String { self + self }\n}\n")
        self.write("pkg/Sources/UI/Box+UI.swift", "extension Box {\n  func draw() {}\n}\n")
        self.assertPasses(CHECK)

    def test_a_type_over_the_limit_across_its_extensions_fails(self):
        self.write(BOX, f"struct Box {{\n{lines(250)}}}\n\nextension Box {{\n{lines(150)}}}\n")
        self.assertFails(CHECK, f"swift:type-lines: {BOX}::Box: 404 (baseline 0)")

    def test_two_types_under_the_limit_in_one_file_pass(self):
        self.write(BOX, f"struct Box {{\n{lines(190)}}}\n\nstruct Lid {{\n{lines(190)}}}\n")
        self.assertPasses(CHECK)

    def test_outside_a_package_the_top_folder_is_the_target(self):
        self.write("app/Box.swift", "final class Box {\n  let a = 1\n}\n")
        self.write("app/more/Box+More.swift", "extension Box {\n  func more() {}\n}\n")
        self.assertFails(CHECK, "swift:type-fanout: app/Box.swift::Box: 1 (baseline 0)")


@unittest.skipUnless(has("swiftlint"), "swiftlint not installed")
class DefaultClosures(GateCase):
    def setUp(self):
        super().setUp()
        self.configure()

    def test_required_closures_and_other_defaults_pass(self):
        code = "struct Box {\n  init(done: @escaping (Int) -> Void, count: Int = 3, table: [String: () -> Void] = [:]) {}\n}\n"
        self.write(BOX, code)
        self.assertPasses(CHECK)

    def test_a_defaulted_closure_fails_per_function_with_its_count(self):
        code = (
            "struct Box {\n  init(\n    done: @escaping (Int) -> Void = { _ in },\n    now: () -> Date = Date.init,\n"
            "    name: String = \"(\"\n  ) {}\n  func run(then: (() -> Void)? = nil) {}\n}\n"
        )
        self.write(BOX, code)
        self.assertFails(CHECK, f"swift:default-closure: {BOX}::Box.init: 2 (baseline 0)", f"{BOX}::Box.run: 1 (baseline 0)")

    def test_a_commented_out_signature_and_an_autoclosure_default_pass(self):
        code = "struct Box {\n  // func old(done: () -> Void = {}) {}\n  func run(count: @autoclosure () -> Int = 3) {}\n  let url = \"http://x\"\n}\n"
        self.write(BOX, code)
        self.assertPasses(CHECK)

    def test_a_stored_closure_with_a_default_and_a_typealias_of_one_fail(self):
        code = (
            "typealias Handler = (Int) -> Void\n\nstruct Box {\n  var onDone: () -> Void = {}\n  var count: Int = 3\n"
            "  var done: (() -> Void)?\n  func run(then: Handler = { _ in }) {}\n}\n"
        )
        self.write(BOX, code)
        out = self.assertFails(CHECK, f"{BOX}::Box.onDone: 1 (baseline 0)", f"{BOX}::Box.run: 1 (baseline 0)")
        self.assertNotIn("Box.count", out)
        self.assertNotIn("Box.done", out)


@unittest.skipUnless(has("cargo"), "cargo not installed")
class InlineRustTests(GateCase):
    MANIFEST = '[package]\nname = "t"\nversion = "0.1.0"\nedition = "2021"\n\n[workspace]\n'

    def setUp(self):
        super().setUp()
        self.configure()
        self.write("core/Cargo.toml", self.MANIFEST)
        self.write(".gitignore", "target/\nCargo.lock\n")
        self.write("core/src/lib.rs", "pub mod a;\n")

    def test_a_named_test_module_passes_and_a_body_fails(self):
        self.write("core/src/a.rs", "pub fn a() {}\n\n#[cfg(test)]\nmod tests;\n")
        self.write("core/src/a/tests.rs", "#[test]\nfn works() {}\n")
        self.assertPasses(CHECK)
        self.write("core/src/a.rs", "pub fn a() {}\n\n#[cfg(test)]\n#[allow(unused)]\nmod tests {\n    #[test]\n    fn works() {}\n}\n")
        self.assertFails(CHECK, "rust:inline-tests: core/src/a.rs: 1 (baseline 0)", "core/src/a.rs:3")

    def test_a_feature_gated_body_and_a_loose_test_fail(self):
        self.write("core/src/lib.rs", "pub mod a;\npub mod c;\n")
        self.write("core/src/a.rs", "pub fn a() {}\n\n#[cfg(all(test, unix))]\nmod tests {\n}\n")
        self.write("core/src/c.rs", "pub fn c() {}\n\n#[test]\nfn loose() {}\n")
        self.assertFails(CHECK, "rust:inline-tests: core/src/a.rs: 1 (baseline 0)", "rust:inline-tests: core/src/c.rs: 1 (baseline 0)")


if __name__ == "__main__":
    unittest.main()
