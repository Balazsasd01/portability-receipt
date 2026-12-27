"""Run in the snapshot interpreter. Send only test identities and outcomes."""

import json
import os
import sys
import unittest
from pathlib import Path


class Outcomes(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.records = {}

    def startTest(self, test):
        super().startTest(test)
        if test.id() in self.records:
            raise ValueError("Duplicate test id")
        self.records[test.id()] = "incomplete"

    def addSuccess(self, test):
        self.records[test.id()] = "pass"

    def addFailure(self, test, err):
        self.records[test.id()] = "fail:" + err[0].__name__

    def addError(self, test, err):
        self.records[test.id()] = "error:" + err[0].__name__

    def addSkip(self, test, reason):
        key = getattr(test, "test_case", test).id()
        if not self.records.get(key, "").startswith(("fail:", "error:")):
            self.records[key] = "skip"

    def addExpectedFailure(self, test, err):
        self.records[test.id()] = "xfail"

    def addUnexpectedSuccess(self, test):
        self.records[test.id()] = "unexpected-success"

    def addSubTest(self, test, subtest, err):
        if err:
            if issubclass(err[0], test.failureException):
                self.addFailure(test, err)
            else:
                self.addError(test, err)


if __name__ == "__main__":
    root = Path.cwd()
    sys.path[:0] = [str(root / "src"), str(root)]
    os.environ["PYTHONPATH"] = os.pathsep.join(sys.path[:2])
    suite = unittest.defaultTestLoader.discover(sys.argv[1], pattern=sys.argv[2])
    result = Outcomes()
    suite.run(result)
    Path(sys.argv[3]).write_text(json.dumps(result.records), encoding="utf8")
