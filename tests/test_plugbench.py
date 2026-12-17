import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from plugbench import core
from plugbench.cli import main

ROOT = Path(__file__).resolve().parents[1]


class BundledCollectionTests(unittest.TestCase):
    def test_discovers_six_plugins(self):
        self.assertEqual(len(core.discover_plugins(ROOT)), 6)

    def test_every_bundled_plugin_is_valid(self):
        self.assertEqual(core.validate_all(ROOT), [])

    def test_marketplace_index_is_current(self):
        self.assertEqual(core.marketplace_problems(ROOT), [])

    def test_marketplace_lists_every_plugin_sorted(self):
        index = core.build_marketplace(ROOT)
        names = [entry["name"] for entry in index["plugins"]]
        self.assertEqual(names, sorted(names))
        self.assertIn("release-notes", names)

    def test_search_matches_capability(self):
        matches = core.search_plugins(ROOT, "changelog")
        self.assertEqual([p.name for p in matches], ["release-notes"])

    def test_search_requires_all_terms(self):
        self.assertEqual(core.search_plugins(ROOT, "changelog nonexistent"), [])

    def test_search_empty_query_returns_all(self):
        self.assertEqual(len(core.search_plugins(ROOT, "")), 6)

    def test_find_plugin(self):
        plugin = core.find_plugin(ROOT, "repo-scout")
        self.assertIsNotNone(plugin)
        self.assertIn("hooks.json", plugin.surfaces())
        self.assertIsNone(core.find_plugin(ROOT, "no-such-plugin"))


class TempCollectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / "plugins").mkdir()

    def test_scaffold_creates_valid_plugin(self):
        folder = core.scaffold_plugin(self.tmp, "demo-plugin", "Use when a demo needs a playbook.")
        self.assertTrue((folder / "plugin.json").is_file())
        self.assertEqual(core.validate_all(self.tmp), [])

    def test_scaffold_rejects_bad_name(self):
        with self.assertRaises(ValueError):
            core.scaffold_plugin(self.tmp, "Bad Name", "Description.")

    def test_scaffold_rejects_duplicate(self):
        core.scaffold_plugin(self.tmp, "demo-plugin", "First.")
        with self.assertRaises(ValueError):
            core.scaffold_plugin(self.tmp, "demo-plugin", "Second.")

    def test_validate_flags_name_folder_mismatch(self):
        folder = core.scaffold_plugin(self.tmp, "demo-plugin", "Description.")
        manifest = json.loads((folder / "plugin.json").read_text())
        manifest["name"] = "other-name"
        (folder / "plugin.json").write_text(json.dumps(manifest))
        problems = core.validate_all(self.tmp)
        self.assertTrue(any("does not match" in p for p in problems))

    def test_validate_flags_bad_version(self):
        folder = core.scaffold_plugin(self.tmp, "demo-plugin", "Description.")
        manifest = json.loads((folder / "plugin.json").read_text())
        manifest["version"] = "v1"
        (folder / "plugin.json").write_text(json.dumps(manifest))
        problems = core.validate_all(self.tmp)
        self.assertTrue(any("version" in p for p in problems))

    def test_validate_flags_missing_surface(self):
        folder = self.tmp / "plugins" / "bare-plugin"
        folder.mkdir()
        manifest = {
            "name": "bare-plugin",
            "version": "1.0.0",
            "description": "Nothing inside.",
            "author": "Aryanmouli Cherupalli",
            "category": "productivity",
            "capabilities": [],
        }
        (folder / "plugin.json").write_text(json.dumps(manifest))
        problems = core.validate_all(self.tmp)
        self.assertTrue(any("no skills" in p for p in problems))

    def test_install_copies_and_refuses_overwrite(self):
        core.scaffold_plugin(self.tmp, "demo-plugin", "Description.")
        dest = self.tmp / "installed"
        target = core.install_plugin(self.tmp, "demo-plugin", dest)
        self.assertTrue((target / "plugin.json").is_file())
        with self.assertRaises(ValueError):
            core.install_plugin(self.tmp, "demo-plugin", dest)

    def test_install_unknown_plugin_raises(self):
        with self.assertRaises(ValueError):
            core.install_plugin(self.tmp, "ghost", self.tmp / "installed")

    def test_index_round_trip(self):
        core.scaffold_plugin(self.tmp, "demo-plugin", "Description.")
        self.assertTrue(core.marketplace_problems(self.tmp))
        core.write_marketplace(self.tmp)
        self.assertEqual(core.marketplace_problems(self.tmp), [])


class CliTests(unittest.TestCase):
    def test_list_and_validate_exit_zero(self):
        self.assertEqual(main(["--root", str(ROOT), "list"]), 0)
        self.assertEqual(main(["--root", str(ROOT), "validate"]), 0)

    def test_show_unknown_exits_one(self):
        self.assertEqual(main(["--root", str(ROOT), "show", "ghost"]), 1)

    def test_search_exit_codes(self):
        self.assertEqual(main(["--root", str(ROOT), "search", "standup"]), 0)
        self.assertEqual(main(["--root", str(ROOT), "search", "zzzzzz"]), 1)


if __name__ == "__main__":
    unittest.main()
