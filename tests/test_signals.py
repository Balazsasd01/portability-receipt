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

    def test_explicit_pytest_cases(self):
        def collect(*marks):
            code = "".join(f"@pytest.mark.parametrize({m})\n" for m in marks)
            fn = ast.parse(code + "def test(x): assert x").body[0]
            return {"test": signals(fn)}

        two = collect("'x', [1,2]")
        four = collect("'x', [1,2]", "argnames='y', argvalues=(3,4)")
        self.assertIn("4 to 2", compare_tests(four, two)["test"])
        self.assertIn("2 to 1", compare_tests(two, collect())["test"])
        self.assertFalse(compare_tests(two, four))
        for values in ("CASES", "[*CASES]", "make_cases()"):
            dynamic = collect(f"'x', {values}")
            self.assertFalse(compare_tests(two, dynamic))
            self.assertFalse(compare_tests(dynamic, two))
