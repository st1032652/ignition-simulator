"""Build Jesko samples. Pass the 23-59-49, 23-59-01, 00-00-14 M4As in order."""
import subprocess
import sys
import wave

import numpy as np
from scipy.signal import butter, sosfiltfilt
from scipy.interpolate import PchipInterpolator

rate = 24000


def decode(path):
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(rate),
        "-f", "f32le", "-"])
    return np.frombuffer(raw, "<f4").astype(float)


rev, road, ignition = map(decode, sys.argv[1:4])
start = ignition[round(2.96*rate):round(6.28*rate)].copy()
start[:480] *= np.linspace(0, 1, 480)
start[-480:] *= np.linspace(1, 0, 480)
with wave.open("assets/jesko-start.wav", "wb") as out:
    out.setparams((1, 2, rate, 0, "NONE", "NONE"))
    out.writeframes(np.rint(32767*np.tanh(start*.97)).astype("<i2").tobytes())

# Track the fourth engine order (eight firing events per 720 degrees).
# Use separate curves on either side of a shift to avoid stretching the cut.
rows = []


def extract(source, anchors, centres):
    times, firing = np.array(anchors).T
    angle = PchipInterpolator(times, firing/8).antiderivative()
    grid = np.linspace(times[0], times[-1], 4096)
    seconds = PchipInterpolator(angle(grid), grid, extrapolate=False)
    lo, hi = int(times[0]*rate), int(times[-1]*rate)
    clean = sosfiltfilt(butter(3, [35, 8000], fs=rate, btype="bandpass",
                               output="sos"), source[lo:hi])
    for t in centres:
        positions = seconds(angle(t) + np.arange(-4096, 4096)/1024)
        if not np.isfinite(positions).all():
            raise ValueError(f"Insufficient cycles around {t}")
        y = np.interp(positions*rate-lo, np.arange(len(clean)), clean)
        y -= y.mean()
        rms = y.reshape(8, 1024).std(axis=1)
        y /= np.interp(np.arange(len(y)), np.arange(8)*1024+512, rms)
        # Align the strongest common orders with the previous speed band.
        offset = 0
        if rows:
            ref = rows[-1][1][:-1].reshape(7, 1024).mean(0)
            avg = y.reshape(8, 1024)[1:-1].mean(0)
            offset = np.fft.irfft(np.fft.rfft(avg)*np.fft.rfft(ref).conj()).argmax()
        rows.append((round(angle(t, 1)*120), y[offset:offset+7169]))


extract(ignition, [(61.7,58),(62.5,57.4),(63,57.8),(63.7,58)], [62.6])
extract(road, [(5.7,71),(6.5,69.5),(7.2,69),(8,79),(8.5,80),
               (8.7,93),(9,107),(9.2,130),(9.35,152),(9.49,151)],
        [6.5,8.36,9,9.19])
extract(ignition, [(14,99),(15,99.7),(16,100)], [15])
extract(road, [(9.56,145),(9.65,143),(9.8,179),(10,218),(10.2,262),
               (10.4,297),(10.6,335),(10.8,367),(11,402),(11.2,434),
               (11.4,465),(11.6,498),(11.67,506)],
        [9.8,10,10.2,10.4,10.6,10.8,11,11.2,11.4])
extract(rev, [(1.78,421),(1.95,461),(2.1,491),(2.22,498)], [2.12])
rows.sort(key=lambda item: item[0])
pull = len(rows)
extract(rev, [(4.28,248),(4.5,202),(4.6,187),(4.7,174),(4.8,160),
              (4.9,146),(5,132),(5.2,94),(5.4,84),(5.6,83)],
        [4.97,4.8,4.62,4.46])
with open("assets/jesko-cycles.pcm","wb") as out:
    out.write(np.array([pull],"<i2").tobytes())
    for rpm, y in rows:
        print(rpm, end=" ")
        out.write(np.array([rpm],"<i2").tobytes())
        out.write(np.rint(32767*np.tanh(y*.24)).astype("<i2").tobytes())
