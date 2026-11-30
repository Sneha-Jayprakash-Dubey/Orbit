from pathlib import Path
import subprocess
import sys

backend = Path(__file__).resolve().parent
command = [
    sys.executable, "-m", "pytest", "-q", "--tb=line",
    "-p", "no:cacheprovider", "tests/test_workflow.py",
]
result = subprocess.run(command, text=True, cwd=backend, timeout=120)
output = backend / "test_output.txt"
output.write_text(result.stdout + "\n---STDERR---\n" + result.stderr, encoding="utf-8")
print(result.stdout, end="")
raise SystemExit(result.returncode)
