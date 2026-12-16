"""O1/O2 processing. All input amplitudes in microvolts."""
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
from scipy.signal import butter, iirnotch, sosfiltfilt, tf2sos, welch


@lru_cache(None)
def filters(fs):
    notch = tf2sos(*iirnotch(50, 30, fs=fs))
    band = butter(4, [2, 35], fs=fs, btype="bandpass", output="sos")
    return np.vstack([notch, band])


def clean(x, fs):
    return sosfiltfilt(filters(fs), x - x.mean(axis=0), axis=0)


@dataclass
class Frame:
    wave: np.ndarray
    psd: np.ndarray
    noise: np.ndarray
    power: np.ndarray
    quality: list


def inspect(raw, fs):
    # Use the centre two seconds, leaving 0.5 s on both ends for filter transients.
    x = raw[-3*fs:]
    if x.shape != (3*fs, 2) or not np.isfinite(x).all():
        raise ValueError("需连续三秒有效的双通道数据")
    mid = slice(fs//2, fs//2+2*fs)
    y = clean(x, fs)[mid]
    f, before = welch(x[mid], fs, nperseg=2*fs, axis=0)
    _, p = welch(y, fs, nperseg=2*fs, axis=0)
    noise = np.sqrt(.5 * before[(f>=49) & (f<=51)].sum(axis=0))
    power = .5 * p[(f>=8) & (f<=12)].sum(axis=0)
    quality = []
    for i in range(2):
        if np.abs(x[mid,i]).max() >= 185000:
            status = "饱和"
        elif np.std(y[:,i]) < .3:
            status = "平线"
        elif np.abs(y[:,i]).max() > 150:
            status = "大波动"
        elif noise[i] > 100:
            status = "工频强"
        else:
            status = "可用"
        quality.append(status)
    return Frame(y, p[:81], noise, power, quality)


class Decoder:
    def __init__(self):
        self.samples = [[], []]
        self.channel = None
        self.closed = None
        self.history = []

    def learn(self, stage, frame):
        self.samples[stage].append([v if q == "可用" else np.nan
                                    for v,q in zip(frame.power, frame.quality)])

    def fit(self):
        candidates = []
        for i in range(2):
            levels = []
            for group in self.samples:
                vals = [row[i] for row in group if np.isfinite(row[i])]
                if len(vals) < max(6, .7*len(group)):
                    break
                levels.append(np.percentile(vals, [25,50,75]))
            if len(levels) == 2:
                a,b = levels
                if b[1] >= 1.5*a[1] and b[0] > a[2] and a[1] > 0:
                    candidates.append((b[0]/a[2], i, a[1], b[1]))
        if not candidates:
            return False
        _,self.channel,self.low,self.high = max(candidates)
        return True

    def reset_state(self):
        self.closed = None
        self.history.clear()

    def update(self, frame):
        i = self.channel
        if i is None or frame.quality[i] != "可用":
            self.reset_state()
            return None
        self.history.append(frame.power[i])
        self.history = self.history[-3:]
        if len(self.history) == 3:
            level = np.log(max(1e-12,np.median(self.history))/self.low)/np.log(self.high/self.low)
            if level > .62:
                self.closed = True
            elif level < .38:
                self.closed = False
        return self.closed
