# Contributing

We welcome reproducible portability bugs, new probe ideas, and small patches.

1. Open an issue describing the baseline and the failing condition.
2. Provide a small synthetic example with no secrets or proprietary code.
3. Explain the behavior you expect and the platform on which you tested.
4. Add a unittest and include the actual result from your machine.

Do not upload credentials, private paths, raw logs or third-party code without permission.
Run `python -m pip install .` and `python -m unittest discover -s tests -v` before submitting changes.
