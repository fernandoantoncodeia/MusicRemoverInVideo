from vocals_only import cli
from vocals_only.tools import Tools, DemucsCommand


def test_every_option_is_documented_in_help(capsys):
    parser = cli.build_parser()
    help_text = parser.format_help()
    for action in parser._actions:
        assert action.help, f"{action.dest} has no help text"
        for flag in action.option_strings:
            assert flag in help_text
    for needed in ("exit status", "examples", "-vocals", "VOCALS_ONLY_FFMPEG", "INSTALL.md"):
        assert needed in help_text


def test_help_exits_zero(capsys):
    try:
        cli.main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "Remove the music from videos" in capsys.readouterr().out


def test_gpu_present_but_unusable_is_explained(monkeypatch):
    from vocals_only import tools
    monkeypatch.setattr(tools, "ffmpeg_executable", lambda: "ffmpeg")
    monkeypatch.setattr(tools, "ffprobe_executable", lambda: "ffprobe")
    monkeypatch.setattr(tools, "resolve_demucs", lambda cmd: DemucsCommand(["demucs"], "x"))
    monkeypatch.setattr(tools, "detect_device", lambda d: "cpu")
    monkeypatch.setattr(tools.shutil, "which", lambda name: "nvidia-smi.exe" if name == "nvidia-smi" else None)
    result = tools.check_dependencies(None, "auto")
    assert result.device == "cpu" and any("INSTALL.md" in n for n in result.notes)
    assert tools.check_dependencies(None, "cpu").notes == []
