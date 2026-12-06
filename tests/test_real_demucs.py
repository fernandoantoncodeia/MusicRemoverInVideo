"""Opt-in check against a real Demucs. Run with VOCALS_ONLY_REAL_DEMUCS=1 (and VOCALS_ONLY_DEMUCS_CMD if not on PATH)."""
import os

import pytest

from conftest import make_video, probe_file
from vocals_only import cli

pytestmark = [
    pytest.mark.ffmpeg,
    pytest.mark.skipif(not os.environ.get("VOCALS_ONLY_REAL_DEMUCS"), reason="set VOCALS_ONLY_REAL_DEMUCS=1 to run"),
]


def test_real_demucs_end_to_end(tmp_path):
    src = make_video(tmp_path / "a.mp4", duration=8)
    args = [str(src)]
    if os.environ.get("VOCALS_ONLY_DEMUCS_CMD"):
        args += ["--demucs-cmd", os.environ["VOCALS_ONLY_DEMUCS_CMD"]]
    assert cli.main(args) == 0
    assert abs(probe_file(tmp_path / "a-vocals.mp4").audio[0].start_time - probe_file(src).audio[0].start_time) < 0.03
