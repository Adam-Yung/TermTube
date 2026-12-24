r"""What Windows does differently: `\\?\` paths from jscpd 5, and `.cmd` launchers beside npm's shell scripts."""
import os
import unittest

from support import SCRIPTS, GateCase

import sys

sys.path.insert(0, str(SCRIPTS))
import config
import lib


@unittest.skipUnless(os.name == "nt", "Windows only")
class Windows(GateCase):
    def test_an_extended_length_path_is_inside_the_repo(self):
        self.write("web/a.js", "")
        self.assertEqual(lib.relative(self.root, f"\\\\?\\{self.root / 'web' / 'a.js'}"), "web/a.js")

    def test_a_local_node_tool_is_the_launcher_windows_can_run(self):
        self.write("node_modules/.bin/eslint", "#!/bin/sh\n")
        self.write("node_modules/.bin/eslint.cmd", "@exit /b 0\n")
        found = config.Repo.node_tool(type("R", (), {"root": self.root, "cfg": {"node_bin": ["node_modules/.bin"]}}), "eslint")
        self.assertEqual(found.lower(), str(self.root / "node_modules/.bin/eslint.cmd").lower())
        lib.run([found], self.root)
