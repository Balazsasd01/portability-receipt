# Python test impact

From a Git checkout, choose two committed revisions:

```sh
receipt-project impact --base HEAD~1 --ref HEAD --output impact.json
```

No test code is imported or run. The report lists changed paths and separate before and after results. The analyzer follows imports backwards from each changed Python module. It keeps one shortest path per reachable test. The changed_tests field also includes edited tests without a path. Unparsed files are listed explicitly. Renames appear as removal plus addition, so a deleted module still has evidence from the older tree.

For the [Jinja filter change](https://github.com/pallets/jinja/commit/2eb4542cbab101910d220229a8f09c94f76c19d1), the command below finds the path from tests/test_filters.py through the package initializer, environment and defaults to src/jinja2/filters.py.

```sh
receipt-project impact --repo ../jinja --base 20be10e566a505cc47bdec5fa6ad56d5fbdfb4ae --ref 2eb4542cbab101910d220229a8f09c94f76c19d1
```

This is a way to prioritize investigation. Static imports include conditional branches and type-only references. Dynamic imports, fixtures, plugins and data files can be invisible. Do not treat an empty path list as proof that no tests are needed. Both revisions must satisfy the regular Git snapshot rules, including the restriction on symlinks.

To select context for one entry, use `receipt-project context src/jinja2/filters.py --budget 15000`. The budget counts source bytes. Check entry_in_budget and omitted before relying on the selection. Imports are cached by file content and module name under .receipt/index for context. Impact uses a temporary cache shared by the two revisions. No file contents are sent to a model.
