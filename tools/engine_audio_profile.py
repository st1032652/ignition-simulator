#!/usr/bin/env python3
"""Measure engine-reference clips and captured simulator audio side by side.

The script decodes local audio with FFmpeg, then reports windowed level,
spectral colour, noisiness, and an approximate firing-event rate. It never
copies audio into the repository. The estimated RPM is only a guide: exhaust
harmonics and road noise can cause octave errors, so use it to find segments,
not as a dyno measurement.

Examples:
  python tools/engine_audio_profile.py \
    --input 'E60 M5=/path/to/reference.m4a' --cylinders 'E60 M5=10' \
    --input 'E60 simulator=/path/to/capture.wav' --cylinders 'E60 simulator=10' \
    --output /tmp/e60-a-b.csv

Requires ffmpeg, numpy, and scipy.
"""

from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft


SAMPLE_RATE = 22_050
WINDOW_SECONDS = 0.50
HOP_SECONDS = 0.125
BANDS = ((20, 80), (80, 250), (250, 1_000), (1_000, 4_000), (4_000, 10_000))


def parse_pairs(values: list[str], option: str) -> dict[str, str]:
    pairs: dict[str, str] = {}
    for value in values:
        label, separator, item = value.partition("=")
        if not separator or not label.strip() or not item.strip():
            raise ValueError(f"{option} must use LABEL=VALUE: {value!r}")
        pairs[label.strip()] = item.strip()
    return pairs


def decode(path: Path) -> np.ndarray:
    command = [
        "ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1",
        "-ar", str(SAMPLE_RATE), "-f", "f32le", "pipe:1",
    ]
    result = subprocess.run(command, check=False, capture_output=True)
    if result.returncode:
        message = result.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(f"FFmpeg could not decode {path}: {message}")
    return np.frombuffer(result.stdout, dtype="<f4").copy()


def event_rate(frame: np.ndarray) -> tuple[float, float]:
    frame = frame - np.mean(frame)
    if np.max(np.abs(frame)) < 1e-5:
        return 0.0, 0.0
    frame = frame * np.hanning(len(frame))
    fft_size = next_fast_len(2 * len(frame))
    spectrum = rfft(frame, fft_size)
    correlation = irfft(spectrum * np.conjugate(spectrum), fft_size)[: len(frame)]
    if correlation[0] <= 1e-12:
        return 0.0, 0.0
    correlation /= correlation[0]
    low_lag = max(1, int(SAMPLE_RATE / 800))
    high_lag = min(len(correlation) - 2, int(SAMPLE_RATE / 25))
    lag = low_lag + int(np.argmax(correlation[low_lag:high_lag]))
    # Parabolic interpolation reduces quantization noise in the pitch track.
    left, center, right = correlation[lag - 1 : lag + 2]
    denominator = left - 2 * center + right
    shift = 0.5 * (left - right) / denominator if abs(denominator) > 1e-9 else 0.0
    period = lag + float(np.clip(shift, -0.5, 0.5))
    return SAMPLE_RATE / period, float(center)


def analyze(label: str, path: Path, cylinders: int | None) -> list[dict[str, float | str]]:
    audio = decode(path)
    window = int(WINDOW_SECONDS * SAMPLE_RATE)
    hop = int(HOP_SECONDS * SAMPLE_RATE)
    rows: list[dict[str, float | str]] = []
    for start in range(0, max(1, len(audio) - window + 1), hop):
        frame = audio[start : start + window]
        if len(frame) != window:
            continue
        rms = float(np.sqrt(np.mean(frame * frame)))
        if rms < 1e-4:
            continue
        windowed = (frame - np.mean(frame)) * np.hanning(window)
        power = np.abs(rfft(windowed)) ** 2
        freqs = np.fft.rfftfreq(window, 1 / SAMPLE_RATE)
        total = float(np.sum(power)) + 1e-20
        centroid = float(np.sum(freqs * power) / total)
        flatness = float(np.exp(np.mean(np.log(power + 1e-20))) / (np.mean(power) + 1e-20))
        band_levels = []
        for low, high in BANDS:
            band_power = float(np.sum(power[(freqs >= low) & (freqs < high)]))
            band_levels.append(10 * np.log10((band_power + 1e-20) / total))
        firing_hz, periodicity = event_rate(frame)
        estimated_rpm = (firing_hz * 120 / cylinders) if cylinders else 0.0
        rows.append({
            "label": label,
            "time_s": start / SAMPLE_RATE,
            "rms_dbfs": 20 * np.log10(rms + 1e-12),
            "centroid_hz": centroid,
            "flatness": flatness,
            "band_20_80_db": band_levels[0],
            "band_80_250_db": band_levels[1],
            "band_250_1000_db": band_levels[2],
            "band_1k_4k_db": band_levels[3],
            "band_4k_10k_db": band_levels[4],
            "firing_hz_est": firing_hz,
            "firing_periodicity": periodicity,
            "rpm_est_4stroke": estimated_rpm,
        })
    return rows


def summarize(label: str, rows: list[dict[str, float | str]]) -> str:
    if not rows:
        return f"{label}: no audible windows found"
    def median(field: str) -> float:
        return float(np.median([float(row[field]) for row in rows]))
    return (
        f"{label}: {len(rows)} windows, "
        f"RMS {median('rms_dbfs'):.1f} dBFS, "
        f"centroid {median('centroid_hz'):.0f} Hz, "
        f"flatness {median('flatness'):.3f}, "
        f"event rate {median('firing_hz_est'):.1f} Hz"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", action="append", default=[], metavar="LABEL=PATH")
    parser.add_argument("--cylinders", action="append", default=[], metavar="LABEL=COUNT")
    parser.add_argument("--output", type=Path, help="write the per-window comparison as CSV")
    args = parser.parse_args()
    if not args.input:
        parser.error("provide at least one --input LABEL=PATH")
    try:
        inputs = parse_pairs(args.input, "--input")
        cylinder_map = parse_pairs(args.cylinders, "--cylinders")
        all_rows: list[dict[str, float | str]] = []
        for label, raw_path in inputs.items():
            path = Path(raw_path).expanduser()
            if not path.is_file():
                raise FileNotFoundError(f"{label}: file not found: {path}")
            cylinders = int(cylinder_map[label]) if label in cylinder_map else None
            rows = analyze(label, path, cylinders)
            all_rows.extend(rows)
            print(summarize(label, rows))
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("w", newline="", encoding="utf-8") as output:
                writer = csv.DictWriter(output, fieldnames=list(all_rows[0]))
                writer.writeheader()
                writer.writerows(all_rows)
            print(f"Wrote {len(all_rows)} windows to {args.output}")
    except (ValueError, RuntimeError, FileNotFoundError) as error:
        print(error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
