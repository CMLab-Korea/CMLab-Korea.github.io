"""Verify that the actual Pages staging allowlist excludes JCR inputs and fixtures."""
from pathlib import Path
import shlex
import sys
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_journal_metrics import validate_public_projection
import json

workflow = (ROOT / ".github/workflows/deploy.yml").read_text()
copy_lines = [line.strip() for line in workflow.splitlines() if line.strip().startswith("cp ") and "_site/" in line]
assert len(copy_lines) == 1, "Review the Pages staging command"
command = shlex.split(copy_lines[0])
assert command[:3] == ["cp", "-r", "--"] and command[-1] == "_site/", "Review the Pages staging command"
sources = command[3:-1]
assert set(sources) == {"*.html", "assets", "data", "robots.txt", ".nojekyll"}, "Review the Pages input allowlist"
install_lines = [shlex.split(line.strip()) for line in workflow.splitlines()
                 if line.strip().startswith("install ") and "_site/" in line]
assert install_lines == [["install", "-D", "--", "ko/index.html", "_site/ko/index.html"]], (
    "Only the approved Korean landing page belongs in Pages staging")
with TemporaryDirectory() as tmp:
    fixture = Path(tmp)
    (fixture / "ko").mkdir()
    (fixture / "ko/index.html").write_bytes((ROOT / "ko/index.html").read_bytes())
    (fixture / "ko/private-notes.txt").touch()
    subprocess.run(install_lines[0], cwd=fixture, check=True)
    staged = fixture / "_site/ko"
    assert {path.name for path in staged.iterdir()} == {"index.html"}
    assert (staged / "index.html").read_bytes() == (ROOT / "ko/index.html").read_bytes()
assert '--for-deploy --site-dir _site' in workflow, "Pages must run the staged public projection check"
assert workflow.index("--for-deploy --site-dir _site") < workflow.index("scripts/stage_discoverability.py --site-dir _site"), (
    "Static cards must use the staged Catalog after media previews are generated")
registry = ROOT / "data/journals.json"
validate_public_projection(json.loads(registry.read_text()))
for source in ("data", "assets"):
    for path in (ROOT / source).rglob("*"):
        if path.is_file() and path.suffix in (".json", ".js", ".csv", ".xlsx"):
            assert path.suffix not in (".csv", ".xlsx"), f"Unexpected input file in Pages tree: {path.relative_to(ROOT)}"
            content = path.read_text()
            assert not any(marker in content for marker in ("example.invalid/synthetic-fixture", "Synthetic Vision Category")), (
                f"Synthetic fixture in Pages tree: {path.relative_to(ROOT)}")
print("Pages staging allowlist excludes test fixtures and review inputs; public registry validated.")
