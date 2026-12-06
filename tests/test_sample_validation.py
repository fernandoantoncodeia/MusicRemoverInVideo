"""Real validation: the tool against the real sample video and a real Demucs, original vs transformed.

This runs with the normal test suite, on every change. Skip it for a quick loop with ``pytest -m "not sample"``;
skip it where the sample or Demucs does not exist with VOCALS_ONLY_SKIP_SAMPLE=1.
"""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "sample" / "10_Min_Bis and Tris.mp4"

pytestmark = [pytest.mark.sample, pytest.mark.ffmpeg]


def test_sample_original_vs_transformed(tmp_path):
    if os.environ.get("VOCALS_ONLY_SKIP_SAMPLE"):
        pytest.skip("VOCALS_ONLY_SKIP_SAMPLE is set")
    if not SAMPLE.is_file():
        pytest.skip(f"sample video not present: {SAMPLE}")
    pytest.importorskip("numpy", reason="the validation needs numpy (pip install 'vocals-only[separation]')")

    from vocals_only.errors import DependencyError
    from vocals_only.tools import resolve_demucs

    try:
        resolve_demucs(os.environ.get("VOCALS_ONLY_DEMUCS_CMD"))
    except DependencyError as exc:  # a missing engine must not silently turn the real validation off
        pytest.fail(f"real validation cannot run: {exc} (set VOCALS_ONLY_SKIP_SAMPLE=1 to skip it on purpose)")

    sys.path.insert(0, str(ROOT / "scripts"))
    import validate_sample

    report = tmp_path / "report.json"
    code = validate_sample.main(["--out", str(tmp_path / "work"), "--report", str(report)])
    data = json.loads(report.read_text(encoding="utf-8"))
    failed = [f"{scenario}: {c['name']} -- {c['detail']}"
              for scenario, body in data.items() for c in body["checks"] if not c["ok"]]
    assert code == 0 and not failed, "validation failed:\n" + "\n".join(failed)
