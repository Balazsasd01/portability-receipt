import ast
import unittest

from portability_receipt.guard import compare_tests, signals


def change(before, after):
    def parse(body):
        return {"test": signals(ast.parse("def test(): " + body).body[0])}

    return compare_tests(parse(before), parse(after)).get("test")


class SignalTests(unittest.TestCase):
    def test_equality_to_presence(self):
        self.assertIn(
            "equality", change("assert result == 5", "assert result is not None")
        )
        self.assertIn("equality", change("assert result == 5", "assert result"))
        self.assertIsNone(change("assert result == 5", "assert result == 6"))
        self.assertIsNone(change("assert result == 5", "assert other"))

    def test_exception_broadening(self):
        self.assertIn(
            "broader", change("pytest.raises(KeyError)", "pytest.raises(Exception)")
        )
        self.assertIsNone(change("pytest.raises(Exception)", "pytest.raises(KeyError)"))

    def test_equal_counts(self):
        self.assertIn("skip", change("assert result", "pytest.skip(); assert result"))
        self.assertIsNone(change("assert result", "assert result; assert extra"))
