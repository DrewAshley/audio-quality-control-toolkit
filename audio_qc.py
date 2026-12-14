"""Non-destructive audio QC for spoken-word delivery. Python 3.10+, FFmpeg/ffprobe."""
import argparse
import csv
import json
import math
import re
import subprocess
from pathlib import Path

EXTENSIONS = {".wav", ".mp3", ".flac", ".m4a", ".aiff", ".aac", ".ogg"}

def run(*args):
    return subprocess.run(args, capture_output=True, text=True, check=True, timeout=300)

def finite(value):
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (ValueError, TypeError):
        return None

def parse_loudnorm(log):
    matches = re.findall(r'\{[^{}]*"input_i"[^{}]*\}', log, re.S)
    if not matches:
        raise ValueError("Loudness measurement missing")
    return json.loads(matches[-1])

def overall_stats(log):
    overall = log.rsplit("Overall", 1)[-1]
    def metric(key):
        match = re.search(re.escape(key) + r":\s*([^\s]+)", overall)
        return finite(match.group(1)) if match else None
    return metric("RMS level dB"), metric("Peak level dB")

def measure(path):
    probe = json.loads(run("ffprobe", "-v", "error", "-select_streams", "a:0",
                         "-show_streams", "-show_format", "-of", "json", str(path)).stdout)
    stream = probe["streams"][0]
    duration = finite(stream.get("duration")) or finite(probe["format"].get("duration"))
    log = run("ffmpeg", "-nostdin", "-hide_banner", "-i", str(path), "-map", "0:a:0",
              "-af", "astats=metadata=0:reset=0,silencedetect=noise=-50dB:d=0.5",
              "-f", "null", "-").stderr
    loud = parse_loudnorm(run("ffmpeg", "-nostdin", "-hide_banner", "-i", str(path),
                              "-map", "0:a:0", "-af", "loudnorm=print_format=json",
                              "-f", "null", "-").stderr)
    rms, peak = overall_stats(log)
    silences = [float(x) for x in re.findall(r"silence_duration:\s*([\d.]+)", log)]
    return {"duration_s": duration, "codec": stream.get("codec_name"),
            "sample_rate_hz": int(stream["sample_rate"]), "channels": int(stream["channels"]),
            "bit_rate_bps": finite(stream.get("bit_rate")),
            "integrated_lufs": finite(loud.get("input_i")), "true_peak_dbtp": finite(loud.get("input_tp")),
            "rms_dbfs": rms, "sample_peak_dbfs": peak,
            "silence_events": len(silences), "silence_total_s": round(sum(silences), 3)}

def evaluate(metrics, profile):
    issues = []
    def bounds(key, low=None, high=None):
        value = metrics.get(key)
        if value is None:
            issues.append(f"{key}: unavailable")
        elif (low is not None and value < low) or (high is not None and value > high):
            issues.append(f"{key}: {value} outside [{low}, {high}]")
    for key, limits in profile.get("bounds", {}).items():
        bounds(key, *limits)
    for key, allowed in profile.get("allowed", {}).items():
        if metrics.get(key) not in allowed:
            issues.append(f"{key}: {metrics.get(key)} not in {allowed}")
    return issues

def scan(paths, profile):
    results = []
    for path in paths:
        try:
            metrics = measure(path)
            issues = evaluate(metrics, profile)
            results.append({"file": str(path), "status": "FAIL" if issues else "PASS",
                            "issues": issues, **metrics})
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError) as exc:
            results.append({"file": str(path), "status": "ERROR", "issues": [type(exc).__name__]})
    return results

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Audio file or folder (recursive)")
    parser.add_argument("--profile", type=Path, default=Path(__file__).with_name("spoken_word.json"))
    parser.add_argument("--output", type=Path, default=Path("qc-report.json"))
    args = parser.parse_args(argv)
    if args.output.suffix.lower() not in {".json", ".csv"}:
        parser.error("output must end in .json or .csv")
    if args.output.exists():
        parser.error("output exists; choose a new path")
    paths = sorted(p for p in args.input.rglob("*") if p.is_file() and p.suffix.lower() in EXTENSIONS) if args.input.is_dir() else [args.input]
    if not paths or not args.input.exists():
        parser.error("no audio files found")
    profile = json.loads(args.profile.read_text())
    results = scan(paths, profile)
    if args.output.suffix.lower() == ".csv":
        keys = ["file", "status", "issues"] + sorted(set().union(*(r.keys() for r in results)) - {"file","status","issues"})
        with args.output.open("x", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows({**r, "issues": "; ".join(r["issues"])} for r in results)
    else:
        with args.output.open("x", encoding="utf-8") as f:
            json.dump({"profile": profile, "results": results}, f, indent=2, allow_nan=False)
    for r in results:
        print(f'{r["status"]:5} {r["file"]}')
    return 2 if any(r["status"] == "ERROR" for r in results) else int(any(r["status"] == "FAIL" for r in results))

if __name__ == "__main__":
    raise SystemExit(main())
