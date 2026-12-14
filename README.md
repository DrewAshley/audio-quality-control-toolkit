# Audio Quality Control Toolkit

**Portfolio demonstration — not a proprietary ElevenLabs or production-certified tool.**

A batch, read-only Python/FFmpeg command-line checker for audiobook chapters and podcast masters. It separates objective measurements from editorial listening decisions.

## Run
Install Python 3.10+ and FFmpeg (both `ffmpeg` and `ffprobe` on PATH). No Python packages required.
```bash
python audio_qc.py ./masters --output qc-report.json
python audio_qc.py episode.wav --profile spoken_word.json --output episode.csv
python -m unittest -v
```
Exit 0 = all files pass configured checks; 1 = any fail; 2 = processing error or invalid CLI usage. Reports contain local paths; redact before sharing. No source files are modified.

## Measurement and interpretation
- FFprobe: first audio stream, codec, sample rate, channels, duration and reported stream bitrate.
- FFmpeg loudnorm: integrated LUFS and true peak (dBTP).
- FFmpeg astats: RMS and sample peak (dBFS), not interchangeable with LUFS/dBTP.
- Silencedetect: intervals below -50 dB for at least 0.5 s; reported, not automatically a defect.
- JSON profile: inclusive bounds and allowed metadata. The included profile is an illustrative internal screen, not ACX certification.
- Silence and unavailable audio metrics do not silently pass. Error rows distinguish unreadable files from measured failures.

## Human sign-off
Listen for edits, missing words, pronunciation, emotional nuance, room tone consistency, clipping already baked into recordings and artifacts. A sample peak near full scale is only a warning proxy, not proof of clipping. The script does **not** measure a calibrated noise floor or prove constant bitrate, narration integrity or distributor acceptance. Check a representative room-tone region by ear and with a suitable meter. Long files can exceed the 300-second subprocess timeout. Multi-stream audio checks the first stream only.

References: [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html) · [FFprobe](https://ffmpeg.org/ffprobe.html).
