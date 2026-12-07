# Installation

`vocals-only` is a Python program that drives two other tools: **ffmpeg** (reads and writes the video) and **Demucs**
(separates voices from music). Install all three, then check the install.

- [Windows](#windows)
- [macOS](#macos)
- [Using the GPU](#using-the-gpu)
- [Checking the installation](#checking-the-installation)
- [Updating and uninstalling](#updating-and-uninstalling)
- [Troubleshooting](#troubleshooting)

Disk: about 3 GB for PyTorch with CUDA (about 1 GB CPU-only on macOS), plus 80 MB for the model that is downloaded on
first use. Plan temporary space of about 1 GB per hour of video audio on the drive used for `TEMP`.

## Windows

1. **Python 3.10 or newer** (3.12 recommended): <https://www.python.org/downloads/> — tick *Add python.exe to PATH*.
   Check with `python --version`.
2. **ffmpeg**:
   ```
   winget install Gyan.FFmpeg
   ```
   Open a **new** terminal afterwards so the PATH is refreshed, and check `ffmpeg -version` and `ffprobe -version`.
3. **vocals-only with Demucs**. The tool is installed from a checkout (clone or download this repository and open a
   terminal in its folder). Best in its own environment, so nothing else on the machine is affected:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -e ".[separation,dev]"
   ```
   `vocals-only` is then available while the environment is active, or run `.venv\Scripts\vocals-only.exe` directly
   (put that folder on `PATH`, or make a shortcut, to use it from anywhere). Leave out `,dev` if you do not want the
   test tools. To install it as a standalone command instead: `pip install pipx`, `pipx ensurepath`, then
   `pipx install ".[separation]"` from the checkout.
4. **GPU** (strongly recommended with an NVIDIA card): follow [Using the GPU](#using-the-gpu). Without it the tool
   still works, on the CPU.

## macOS

1. Install [Homebrew](https://brew.sh), then:
   ```
   brew install python ffmpeg pipx
   pipx ensurepath
   ```
2. Install the tool from a checkout of this repository (terminal in its folder):
   ```
   python3 -m venv .venv && source .venv/bin/activate
   pip install -e ".[separation,dev]"
   ```
   Or as a standalone command: `pipx install ".[separation]"`.
3. **Apple silicon** (M1 and later) uses the GPU through Metal automatically (`--device mps`, picked by `auto`). Intel
   Macs run on the CPU.

## Using the GPU

Demucs runs through PyTorch. What PyTorch can use depends on the build that got installed:

| Hardware | What to install | `--device` |
| --- | --- | --- |
| NVIDIA GPU, Windows or Linux | PyTorch **CUDA build** (below) | `cuda` |
| Apple silicon | the normal PyTorch from `pip` — nothing extra | `mps` |
| nothing suitable | the normal PyTorch from `pip` | `cpu` |

The default `pip install` on Windows gives the **CPU-only** PyTorch. For an NVIDIA GPU replace it with the CUDA build:

```
pip install --force-reinstall --no-deps torch torchaudio --index-url https://download.pytorch.org/whl/cu128
```

(With `pipx`: `pipx runpip vocals-only install --force-reinstall --no-deps torch torchaudio --index-url https://download.pytorch.org/whl/cu128`.)

Notes:

- `cu128` (CUDA 12.8) is required for **GeForce RTX 50-series (Blackwell)** cards such as the RTX 5080, and works for
  older cards (RTX 20/30/40 series) too. You do **not** install the CUDA toolkit; the PyTorch wheel brings what it
  needs. You only need a recent NVIDIA driver (`nvidia-smi` should work).
- `--no-deps` keeps `torch` and `torchaudio` as a matched pair and leaves the rest of the environment alone. Both must
  come from the same index, or PyTorch fails to load (`Could not load this library: ...torchaudio.pyd`).
- Check that it worked:
  ```
  python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
  ```
  The version must end in `+cu128` and the second value must be `True`. Run that with the same Python that has Demucs
  (for a checkout, the `.venv` one).
- The tool picks the GPU on its own (`--device auto`) and prints the device it uses at the start:
  `Demucs 4.1.0, model htdemucs, device cuda`. If an NVIDIA GPU is present but PyTorch cannot use it, it says so
  and falls back to the CPU.
- Measured: 11 minutes of audio on an RTX 5080 take about 30 seconds in total, against roughly real time on a fast CPU.

## Checking the installation

```
vocals-only --version
vocals-only --help
```

Then try it on a short video (the first run downloads the model, so it takes longer):

```
vocals-only some-video.mp4 --dry-run     # shows what would happen, needs no dependencies
vocals-only some-video.mp4               # does it for real
```

Missing dependencies are detected **before any file is touched** and reported with how to install them, for example:
`error: ffmpeg not found on PATH (or set VOCALS_ONLY_FFMPEG); install it with: winget install Gyan.FFmpeg`.

Where things are looked for:

| Tool | Found through |
| --- | --- |
| ffmpeg, ffprobe | `PATH`, or the environment variables `VOCALS_ONLY_FFMPEG` / `VOCALS_ONLY_FFPROBE` |
| Demucs | `--demucs-cmd`, else `demucs` on `PATH`, else `python -m demucs` in the Python that runs the tool |

## Updating and uninstalling

```
git pull && pip install -e ".[separation]"     # update (from the checkout, environment active)
pip uninstall vocals-only                      # remove (with pipx: pipx uninstall vocals-only)
```

Model files live in the PyTorch cache (`%USERPROFILE%\.cache\torch\hub` on Windows, `~/.cache/torch/hub` on macOS) and
can be deleted to reclaim 80 MB.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `ffmpeg not found` | Install ffmpeg and open a **new** terminal; or set `VOCALS_ONLY_FFMPEG` to its full path |
| `Demucs not found` | `pip install ".[separation]"` from the checkout, or point to it with `--demucs-cmd` |
| `Demucs ... failed its self-check: ... No module named 'numpy'` | Demucs needs numpy but does not declare it: `pip install numpy` (the `[separation]` extra includes it) |
| `--only-beeps needs numpy` | Same fix: `pip install numpy`. This mode needs ffmpeg and numpy only, not Demucs |
| `--keep-beeps needs numpy` | `pip install numpy` (the `[separation]` extra includes it). Without it the automatic beep check is skipped |
| `Could not load this library: ...torchaudio.pyd` | `torch` and `torchaudio` come from different builds. Reinstall both from the same index (see [Using the GPU](#using-the-gpu)) |
| Prints `device cpu` and a note about an NVIDIA GPU | PyTorch is the CPU build. Install the CUDA build (see above) |
| `CUDA out of memory` | Close other GPU programs, lower `--segment-minutes`, or use `--device cpu` |
| `not enough free disk space for temporary files` | Point `TEMP` (Windows) or `TMPDIR` (macOS) at a drive with more room |
| Very slow | You are on the CPU. Check the `device` line printed at the start |
| First run seems stuck | It is downloading the 80 MB model; later runs start at once |
