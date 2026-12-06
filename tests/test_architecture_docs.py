import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_architecture_documents_and_gate_records():
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_architecture_docs.py")],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stdout + proc.stderr
