"""Generate two actual receipts without modifying an existing repository."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def demo(out):
    with TemporaryDirectory() as tmp:
        repo = Path(tmp)

        def git(*args):
            subprocess.run(["git", "-C", tmp, *args], check=True, capture_output=True)

        git("init", "-q")
        git("config", "user.name", "Local demo")
        git("config", "user.email", "demo@example.invalid")
        (repo / "teams.csv").write_text("team,goals\nBudapest,2\n", encoding="utf8")
        for fragile in [True, False]:
            code = """from pathlib import Path

def read_teams():
    return Path("teams.csv").read_text(encoding="utf-8")

assert "Budapest,2" in read_teams()
"""
            if fragile:
                code += 'print("Gól")\n'
            (repo / "league.py").write_text(code, encoding="utf8")
            git("add", ".")
            git(
                "commit",
                "-qm",
                "Initial export" if fragile else "Remove console decoration",
            )
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "portability_receipt",
                    "--repo",
                    tmp,
                    "--output",
                    str(out),
                    "--repair",
                    "--",
                    "{python}",
                    "{repo}/league.py",
                ],
                check=False,
            )
            if result.returncode != 2:
                raise RuntimeError("Expected the committed asset path bug")


if __name__ == "__main__":
    demo(Path(sys.argv[1] if len(sys.argv) > 1 else "demo-report"))
