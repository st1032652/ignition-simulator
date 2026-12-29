"""Rebuild W204 assets from the 23-15-38 start and 23-32-18 driving M4As.

Run from the repo root with both paths in that order. Requires ffmpeg, numpy and scipy.
"""

import subprocess
import sys
import wave

import numpy as np
from scipy.signal import butter, sosfiltfilt

from scipy.interpolate import PchipInterpolator
from scipy.integrate import cumulative_trapezoid
from scipy.ndimage import gaussian_filter1d


def decode(path, rate, channels):
    data = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            path,
            "-ac",
            str(channels),
            "-ar",
            str(rate),
            "-f",
            "f32le",
            "pipe:1",
        ]
    )
    return np.frombuffer(data, "<f4").astype(float)


fs = 24000
src = decode(sys.argv[1], 32000, 2).reshape(-1, 2)
x = decode(sys.argv[2], fs, 1)


def track(t, lo, hi):
    radius = round(fs * min(0.23, 2.35 / lo))
    y = x[round(t * fs) - radius : round(t * fs) + radius]
    s = abs(np.fft.rfft(y * np.hanning(len(y)), fs))[:3000]
    f = np.arange(lo, hi, 0.02)
    hz = f[:, None] * np.arange(1, 65)
    p = np.interp(hz, np.arange(len(s)), s, right=0)
    side = np.interp(hz + f[:, None] * 0.5, np.arange(len(s)), s, right=0)
    scores = (p - side).sum(1)
    return f[np.argmax(scores)]


clip = src[round(2.468 * 32000) : round(5.88 * 32000)].copy()
clip[:224] *= np.linspace(0, 1, 224)[:, None]
clip[-320:] *= np.linspace(1, 0, 320)[:, None]
with wave.open("w204-c63-ignition.wav", "wb") as w:
    w.setparams((2, 2, 32000, 0, "NONE", "NONE"))
    w.writeframes(
        np.clip(np.round(clip * 32768), -32768, 32767).astype("<i2").tobytes()
    )


def row(t, f, slope=0):
    # Integrate a local harmonic-comb frequency tracking the whole 720 degree pattern.
    z = np.linspace(-4.45 / f, 4.45 / f, 29)
    hz = [track(t + d, f + slope * d - 0.89, f + slope * d + 0.89) for d in z]
    hz = gaussian_filter1d(hz, 1.25)
    phi = cumulative_trapezoid(hz, z, initial=0)
    pos = PchipInterpolator(phi - phi[14], z)(np.arange(-4096, 4096) / 1024)
    u = (pos + t) * fs
    a = int(u.min()) - 1200
    b = int(u.max()) + 1200
    y = sosfiltfilt(
        butter(
            4,
            [max(32, 2.4 * f), min(7600, 410 * f)],
            fs=fs,
            btype="bandpass",
            output="sos",
        ),
        x[a:b],
    )
    return np.interp(u - a, np.arange(len(y)), y), hz[14]


def idle():
    t = np.arange(4.61, 6.23, 1 / 32000)
    hz = (
        np.interp(
            t,
            np.arange(4.65, 6.16, 0.1),
            [52, 50, 48, 47, 47, 46, 45, 45, 44, 44, 43, 43, 41, 43, 41, 41],
        )
        / 8
    )
    phi = np.cumsum(hz) / 32000
    y = sosfiltfilt(
        butter(3, [25, 2150], fs=32000, btype="bandpass", output="sos"), src.mean(1)
    )
    return (
        np.interp(
            np.arange(8192) / 1024 + 0.53,
            phi,
            y[round(4.61 * 32000) : round(4.61 * 32000) + len(t)],
        ),
        650 / 120,
    )


# (time in seconds, estimated 720-degree cycles/s, local acceleration in cycles/s²)
pull = [
    (11, 10.38, 0.9),
    (13.8, 11.8, 0.7),
    (15.5, 12.7, 0.6),
    (7.9, 14, 0.9),
    (29.5, 18.14, 1),
    (37.15, 19.35, 2),
    (37.78, 21.35, 3),
    (38.48, 23.2, 4),
    (39.1, 26, 5),
    (42.8, 28.2, 2),
    (40, 30.54, 5),
    (62.35, 31.2, 5),
    (62.87, 34.2, 6),
    (63.45, 36.8, 4),
    (82.4, 39.9, 5),
    (83, 43, 5),
    (83.55, 45.9, 5),
    (84.15, 48.9, 5),
    (84.8, 51.7, 4),
    (85.55, 55.3, 3.5),
    (86.05, 57, 3),
]
coast = [
    (72.25, 26.2, -1),
    (69.06, 27.8, -2),
    (60.17, 30.2, -2),
    (49.94, 32.7, -3.5),
    (49.26, 35.3, -4),
    (58.02, 38.25, -4),
    (90.02, 41.6, -3),
]
rows = []
for p in [None] + pull + coast:
    y, f = idle() if p is None else row(*p)
    y -= y.mean()
    cycles = y.reshape(8, 1024)
    rms = cycles.std(axis=1)
    # Smooth microphone level differences across the capture.
    y /= np.interp(
        np.arange(len(y)),
        np.arange(8) * 1024 + 512,
        np.clip(rms, 0.77 * y.std(), 1.26 * y.std()),
    )
    avg = cycles[1:-1].mean(0)
    if rows:
        corr = np.fft.irfft(
            np.fft.rfft(avg)
            * np.conj(np.fft.rfft(rows[-1][1].reshape(7, 1024).mean(0)))
        )
        offset = corr.argmax()
    else:
        offset = 0
    y = y[offset : offset + 7168]

    rows.append((round(f * 120), y))
# The first word is the count of idle/drive rows. Coast rows follow.
with open("assets/w204-cycles.pcm", "wb") as out:
    out.write(np.array([1 + len(pull)], "<i2").tobytes())
    for rpm, y in rows:
        out.write(np.array([rpm], "<i2").tobytes())
        out.write(
            np.rint(32767 * np.tanh(np.append(y, y[-1]) * 0.22)).astype("<i2").tobytes()
        )
