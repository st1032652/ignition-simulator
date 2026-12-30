"""Build from the 23-53-57 drive and 23-52-41 start clips, in that order."""
import subprocess
import sys
import wave
import numpy as np
from scipy.signal import butter, sosfiltfilt
from scipy.integrate import cumulative_trapezoid

rate = 24000

def decode(path):
    return np.frombuffer(subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(rate),
        "-f", "f32le", "-"]), "<f4").astype(float)

drive, start = map(decode, sys.argv[1:3])
start = start[round(2.46 * rate):]
start *= np.minimum(1, np.arange(len(start)) / 240)
start[-480:] *= np.linspace(1, 0, 480)
with wave.open("assets/revuelto-start.wav", "wb") as out:
    out.setparams((1, 2, rate, 0, "NONE", "NONE"))
    out.writeframes(np.rint(32767 * np.tanh(start * .91)).astype("<i2").tobytes())

# Centre time, estimated cycles per second (720 degrees), local slope.
pull = [(1.43,8.25,-.28),(23.54,21.4,1),(23.99,25.5,14),
        (24.31,30.4,15),(24.62,35.3,15),(24.89,39.9,16),
        (25.39,51.6,34),(28.89,56,7),(29.44,60,6),(29.98,63.7,6),
        (28.12,64.8,12),(28.30,66.8,8),(26.46,70.5,14)]
coast = [(33.07,46.7,-8),(32.7,50,-8),(32.32,53,-8),(31.99,56,-8)]
filtered = sosfiltfilt(butter(3,[39,7900],fs=rate,btype="bandpass",output="sos"),drive)
rows = []
for t, f, slope in pull + coast:
    dt = np.linspace(-5/f,5/f,2001)
    phase = cumulative_trapezoid(f+slope*dt,dt,initial=0)
    times = t + np.interp(np.arange(-4096,4096)/1024,phase-phase[1000],dt)
    y = np.interp(times*rate,np.arange(len(drive)),filtered)
    y -= y.mean()
    rms = y.reshape(8,1024).std(axis=1)
    y /= np.interp(np.arange(len(y)),np.arange(8)*1024+512,rms)
    # Align the dominant orders before blending adjacent speeds.
    avg = y.reshape(8,1024)[1:-1].mean(0)
    offset = 0
    if rows:
        ref = rows[-1].reshape(7,1024).mean(0)
        offset = np.fft.irfft(np.fft.rfft(avg)*np.fft.rfft(ref).conj()).argmax()
    rows.append(y[offset:offset+7168])
with open("assets/revuelto-cycles.pcm","wb") as out:
    out.write(np.array([len(pull)],"<i2").tobytes())
    for (_,f,_), y in zip(pull+coast,rows):
        out.write(np.array([round(f*120)],"<i2").tobytes())
        out.write(np.rint(32767*np.tanh(np.append(y,y[-1])*.24)).astype("<i2").tobytes())
