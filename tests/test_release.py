import unittest

from tools import release


class ReleaseTests(unittest.TestCase):
    def test_data_change_bumps_minor(self):
        self.assertEqual(release.next_version("0.2.3", ["data/ai-search/x.yaml"]), "0.3.0")

    def test_tool_change_bumps_patch(self):
        self.assertEqual(release.next_version("0.2.3", ["tools/build.py"]), "0.2.4")

    def test_changelog_moves_unreleased_notes(self):
        text = ("# Changelog\n\n## [Unreleased]\n\n* Added a row.\n\n## [0.2.0] - 2026-10-30\n\nOld.\n\n"
                "[Unreleased]: https://github.com/chris-fountoulis/ai-search-landscape/compare/v0.2.0...HEAD\n")
        new, notes = release.changelog_with_release(text, "0.3.0", "2027-01-01", "fallback")
        self.assertEqual(notes, "* Added a row.")
        self.assertIn("## [Unreleased]\n\n## [0.3.0] - 2027-01-01\n\n* Added a row.", new)
        self.assertIn("compare/v0.3.0...HEAD", new)
        self.assertIn("[0.3.0]: https://github.com/chris-fountoulis/ai-search-landscape/compare/v0.2.0...v0.3.0", new)

    def test_empty_unreleased_uses_fallback(self):
        text = ("## [Unreleased]\n\n## [0.2.0] - 2026-10-30\n\n"
                "[Unreleased]: https://github.com/chris-fountoulis/ai-search-landscape/compare/v0.2.0...HEAD\n")
        _, notes = release.changelog_with_release(text, "0.2.1", "2027-01-01", "fallback")
        self.assertEqual(notes, "fallback")

    def test_notes_keep_only_public_commit_types(self):
        notes = release.notes_from_subjects(["feat(site): a map", "ci: gate", "release: v0.2.1", "fix: x \u2014 y", "docs: z"])
        self.assertEqual(notes, "### Changes\n\n* a map\n* x, y")

    def test_notes_without_public_commits(self):
        self.assertIn("Maintenance", release.notes_from_subjects(["ci: gate"]))

    def test_second_run_for_same_version_refuses(self):
        text = ("## [Unreleased]\n\n## [0.2.1] - 2027-01-01\n\nx\n\n"
                "[Unreleased]: https://github.com/chris-fountoulis/ai-search-landscape/compare/v0.2.1...HEAD\n")
        with self.assertRaises(SystemExit):
            release.changelog_with_release(text, "0.2.1", "2027-01-01", "fallback")


if __name__ == "__main__":
    unittest.main()
