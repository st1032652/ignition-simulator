"""Estimate short exhaust response filters, not playback loops.

Pass the Jesko start, road, free rev, then Revuelto drive M4As. Each row
contains RPM and twelve 12 ms unit-energy kernels at 24 kHz. The measured
spectral envelope is mapped to a causal front and short reflected arrivals.
No crank phase or audio from the original pull is needed at runtime.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import butter, find_peaks, sosfiltfilt

RATE = 24000
SIZE = 288
FFT = 1024
COUNT = 12


def decode(path):
    pcm = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path,
                                   "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"])
    return np.frombuffer(pcm, "<f4").astype(float)


def kernels(source, time, rpm, cylinders):
    center = round(time * RATE)
    x = source[center-4800:center+4800]
    # Remove the underlying note. Blunt narrow peaks before estimating the
    # broadband response so a recording cannot impose a second engine pitch.
    cutoff = max(280, rpm * cylinders / 120 * 1.12)
    detail = sosfiltfilt(butter(3, [cutoff, 6800], fs=RATE,
                                btype="bandpass", output="sos"), x)
    power = gaussian_filter1d(detail ** 2, 10)
    hits, _ = find_peaks(power[64:-SIZE], distance=95)
    hits = hits[np.argsort(-power[hits+64])[:COUNT]] + 64
    freq = np.fft.rfftfreq(FFT, 1 / RATE)
    for peak in hits:
        segment = detail[peak-32:peak-32+SIZE]
        y = segment * np.hanning(SIZE + 64)[64:]
        mag = np.abs(np.fft.rfft(y, FFT))
        logmag = gaussian_filter1d(np.log(mag + 1e-8), 5)
        # Keep the measured midrange bite. Above 2.8 kHz, avoid boosting
        # diffuse mic noise when normalising the response of a quiet port.
        logmag -= .5 * np.log1p((freq / 2800) ** 4)
        # Real cepstrum to minimum phase.
        cep = np.fft.irfft(logmag)
        cep[1:FFT//2] *= 2
        cep[FFT//2+1:] = 0
        response = np.exp(np.fft.rfft(cep))
        front = np.fft.irfft(response)[:SIZE]
        # Estimate short returns from the autocorrelation of the attack.
        # A random noise tail on every firing overlaps into continuous hiss.
        corr = np.correlate(y, y, mode="full")[SIZE-1:]
        corr /= max(1e-15, corr[0])
        copies, _ = find_peaks(np.abs(corr[14:110]), distance=14)
        copies += 14
        kernel = front.copy()
        for lag in copies[np.argsort(-np.abs(corr[copies]))[:3]]:
            weight = np.clip(corr[lag], -.35, .35)
            kernel[lag:] += weight * front[:-lag]
        kernel *= np.minimum(1, (SIZE - 1 - np.arange(SIZE)) / 40)
        kernel -= kernel.mean()
        yield kernel / np.linalg.norm(kernel)


def write(name, cylinders, rows):
    with Path("assets", name+"-ports.bin").open("wb") as out:
        for rpm, signal, time in rows:
            bank = np.stack(list(kernels(signal, time, rpm, cylinders)))
            if bank.shape != (COUNT, SIZE) or not np.isfinite(bank).all():
                raise ValueError(f"Insufficient transients at {rpm} rpm")
            out.write(np.array([rpm], dtype="<i2").tobytes())
            out.write(np.rint(bank * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    start, road, rev, drive = map(decode, sys.argv[1:])
    write("jesko", 8, [(865,start,62.6), (1500,start,15), (2400,rev,4.7),
          (3270,road,10), (3930,road,10.2), (5025,road,10.6), (6030,road,11),
          (6510,road,11.2), (7391,rev,2.12)])
    write("revuelto", 12, [(rpm,drive,t) for rpm,t in [
          (990,1.43), (2568,23.54), (3060,23.99), (3648,24.31), (4236,24.62),
          (4788,24.89), (6192,25.39), (6720,28.89), (7200,29.44), (8016,28.3),
          (8460,26.46)]])
