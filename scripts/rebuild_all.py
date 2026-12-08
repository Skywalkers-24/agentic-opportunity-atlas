"""Run the full derived-data pipeline in order. Usage: python scripts/rebuild_all.py [--live]"""
import py_compile, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
steps = [["scripts/plain.py"]]
compile_check = ["research_data.py", "build_all.py", "generate_reports.py", "qa.py", "enumerate_portfolio.py"]
after = [["scripts/build_all.py"], ["scripts/generate_reports.py"], ["scripts/plain.py"], ["scripts/validate.py"],
         ["scripts/qa.py"] + (["--live"] if "--live" in sys.argv else [])]
for s in steps:
    print("$", *s, flush=True); subprocess.run([PY, *s], cwd=ROOT, check=True)
for f in compile_check:
    py_compile.compile(str(ROOT / "scripts" / f), doraise=True)
print("compile ok", flush=True)
for s in after:
    print("$", *s, flush=True)
    r = subprocess.run([PY, *s], cwd=ROOT, capture_output=True, text=True)
    print("\n".join((r.stdout + r.stderr).strip().split("\n")[-12:]), flush=True)
    if r.returncode:
        sys.exit(f"step failed: {s}")
