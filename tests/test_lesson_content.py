from copy import deepcopy
import unittest

from evaluation import CONTENT, validate_content


class LessonContentTests(unittest.TestCase):
    def test_bundled_content(self):
        validate_content(CONTENT)

    def test_incomplete_hint_bank(self):
        content = deepcopy(CONTENT)
        content["alternate_hints"]["inner_join"] = ["Only one level"]
        with self.assertRaisesRegex(ValueError, "inner_join requires two distinct"):
            validate_content(content)

    def test_missing_unmatched_fixture(self):
        content = deepcopy(CONTENT)
        practice = content["practice"]
        practice["parents"] = [row for row in practice["parents"] if row[0] != 3]
        with self.assertRaisesRegex(ValueError, "practice .*include no child"):
            validate_content(content)
