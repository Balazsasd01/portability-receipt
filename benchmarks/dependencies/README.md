# A dependency-sensitive Rich test

At [Rich 7ef2d05](https://github.com/Textualize/rich/commit/7ef2d05ca8aa3cb405dab2fdf3282e69cf8089e3), a test compares the exact terminal colors of inline Python code in a Markdown table. The output for print differs with newer Pygments releases. This is a compatibility finding. A change in the expected style can also explain a snapshot mismatch.

| Pygments | Passed | Failed |
|---|---:|---:|
| 2.19.2 (Rich lock file) | 8 | 0 |
| 2.20.0 | 8 | 0 |
| 2.21.0 | 7 | 1 |
| 2.21.1 | 7 | 1 |

[Windows results](rich.json) include the candidate wheel hashes, installed package versions and the eight original test IDs. Each candidate gets a fresh virtual environment. Both trials use that environment with separate source snapshots, home and temporary directories. The report lists changed outcomes in command-line order. A null differences field means the runs could not be compared. An empty list means no outcomes differed.

On main after 0.7.0, `package_changes` lists each changed distribution and its versions in wheel order. A null version means the distribution was absent. A null comparison means fewer than two inventories were available or an inventory was missing. Equal version strings do not guarantee identical builds. In this example only Pygments changed in the recorded inventories.

## Reproduce

Use Bash in a clean development checkout and a fresh Python 3.14 environment. Download only trusted wheels and review the upstream code. Downloads use the network. The matrix installs with --no-index and looks for dependencies alongside each candidate. A venv does not prevent tests or packages from using the network or accessing your files. The expected matrix exit is 2. The verification script checks the exact failures.

```bash
python -m pip install .
git init -q rich-source
git -C rich-source fetch --depth=1 https://github.com/Textualize/rich.git 7ef2d05ca8aa3cb405dab2fdf3282e69cf8089e3
python -m pip download --only-binary=:all: -d wheels pytest==9.2.0 markdown-it-py==4.4.0 Pygments==2.19.2 packaging==26.4 pluggy==1.7.0 iniconfig==2.3.1 mdurl==0.1.2
for version in 2.20.0 2.21.0 2.21.1; do
  python -m pip download --only-binary=:all: -d wheels "Pygments==$version"
done
cd rich-source
status=0
receipt-project matrix tests/test_markdown.py --pytest --ref 7ef2d05ca8aa3cb405dab2fdf3282e69cf8089e3 \
  --with-wheel ../wheels/pytest-9.2.0-py3-none-any.whl \
  --with-wheel ../wheels/markdown_it_py-4.4.0-py3-none-any.whl \
  --wheel ../wheels/pygments-2.19.2-py3-none-any.whl \
  --wheel ../wheels/pygments-2.20.0-py3-none-any.whl \
  --wheel ../wheels/pygments-2.21.0-py3-none-any.whl \
  --wheel ../wheels/pygments-2.21.1-py3-none-any.whl \
  --html ../matrix.html --output ../matrix.json || status=$?
test "$status" = 2
cd ..
python checks/verify_matrix.py matrix.json
```
