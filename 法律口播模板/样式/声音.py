import re
import subprocess

import numpy as np
import 内容
from scipy import signal
from scipy.io import wavfile
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from 样式.时间轴 import SHOTS, SR, N, sound, tune


def db(g):
    return 10 ** (g / 20)


def mix(work):
    enhanced = getattr(内容, "人声增强", False)
    sr, raw = SR, sound()
    s = (raw.mean(axis=1) if enhanced else raw[:, 0]).astype("float64")
    cutoff = 68 if enhanced else 69
    s = signal.sosfilt(signal.butter(2, cutoff, btype="highpass", fs=SR, output="sos"), s)
    if enhanced:
        s = equalize(s)
    keys = tune.get("音量", [])
    if keys:
        s *= db(np.interp(np.arange(len(s)) / sr, *zip(*keys)))
    # Attenuate only the separately identified breaths.
    for a, b in tune.get("气口", []):
        i, j = round(a * sr), round(b * sr)
        s[i:j] *= db(np.interp(np.linspace(0, 1, j - i), [0, 0.23, 0.77, 1], [0, -8, -8, 0]))
    for a, b, g in tune.get("降噪", []):
        v = s[round(a * sr) : round(b * sr)]
        v *= db(np.interp(np.linspace(0, 1, len(v)), [0, 0.21, 0.8, 1], [0, g, g, 0]))

    slices = []
    for index, (name, a, b, *_) in enumerate(SHOTS):
        i, j = a * 1600, b * 1600
        drift = round((a + b) * 0.5 / 30 * tune.get("同步修正", 0) * sr)
        v = s[i + drift : j + drift].copy()
        if len(v) < j - i:
            v = np.pad(v, (0, j - i - len(v)))
        fa, fb = 600 if index else 2450, 600 if index < len(SHOTS) - 1 else 6600
        if enhanced:
            fa = round(sr * {"结果": 0.094, "关键": 0.011}.get(name, 0.013))
            fb = round(sr * {"开场": 0.041, "结尾": 0.24}.get(name, 0.028))
        fa, fb = min(fa, len(v)), min(fb, len(v))
        v[:fa] *= np.sin(np.linspace(0, np.pi / 2, fa)) ** 2
        v[-fb:] *= np.cos(np.linspace(0, np.pi / 2, fb)) ** 2
        slices.append(v)
    x = np.concatenate(slices)
    assert len(x) == N * 1600

    if enhanced:
        x = level_voice(x)
    else:
        x *= db(0.75)
        peak = maximum_filter1d(abs(x), int(0.026 * sr))
        gain = np.minimum(1.0, db(-1.9) / (peak + 1e-10))
        x *= uniform_filter1d(uniform_filter1d(gain, 600), 480)
    wavfile.write(str(work / "混音.wav"), sr, np.repeat(x[:, None], 2, axis=1).astype("float32"))


def equalize(s):
    def light_eq(x, fc, gain, q):
        a = 10 ** (gain / 40)
        w = 2 * np.pi * fc / SR
        a1 = -2 * np.cos(w)
        sn = np.sin(w) / (2 * q)
        return signal.lfilter([1 + sn * a, a1, 1 - sn * a], [1 + sn / a, a1, 1 - sn / a], x)

    s = light_eq(s, 275, -0.85, 1.1)
    s = light_eq(s, 3100, 0.95, 0.8)
    s = light_eq(s, 7260, -0.5, 1.1)

    return s


def level_voice(x):
    sr = SR

    def level(x):
        return 20 * np.log10(x + 1e-10)

    def smooth(x, ms):
        return uniform_filter1d(x, int(sr * ms / 1000))

    rms = level(np.sqrt(np.maximum(0, smooth(x * x, 34))))
    gain = smooth(smooth(np.clip((rms + 25) * 0.39, 0, 4.5), 58), 15)
    x *= db(-gain)

    def loud(x):
        y = np.stack([x, x], axis=1).astype("float32")
        o = subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-f",
                "f32le",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-i",
                "-",
                "-af",
                "ebur128=framelog=verbose:peak=true",
                "-f",
                "null",
                "-",
            ],
            input=y.tobytes(),
            capture_output=True,
            check=True,
        ).stderr.decode()
        l = o.split("Summary:")[-1].split("[out")[0]
        print(l.strip())
        return float(re.search(r"I:\s*([-\d.]+)", l).group(1))

    x *= db(-15.4 - loud(x))

    def limiter(x):
        limit = db(-1.9)
        peak = maximum_filter1d(abs(x), int(0.032 * sr))
        gain = np.minimum(1.0, limit / (peak + 1e-10))
        return x * smooth(smooth(gain, 16), 10)

    x = limiter(x)
    loud(x)
    return x
