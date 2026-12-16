import numpy as np, io, wave, winsound, time
RATE = 22050


def cue_samples(index):
    hz, count, duration = [(520, 1, .85), (980, 2, .36), (700, 3, .2)][index]
    t = np.arange(int(RATE * duration)) / RATE
    fade = np.clip(np.minimum(t, duration-t) / .02, 0, 1)
    note = np.sin(2*np.pi*hz*t) * fade * 10500
    return np.tile(np.r_[note, np.zeros(int(.14*RATE))], count).astype("<i2")


def wav_bytes(samples):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as stream:
        stream.setparams((1, 2, RATE, 0, "NONE", ""))
        stream.writeframes(samples.tobytes())
    return buf.getvalue()


def cue(index):
    try:
        winsound.PlaySound(wav_bytes(cue_samples(index)), winsound.SND_MEMORY | winsound.SND_NODEFAULT)
    except RuntimeError as error:
        raise RuntimeError("音频播放失败，请检查 Windows 输出设备并重新试听。") from error


def audition():
    for i, label in enumerate(("一声长低音 → 睁眼", "两声高音 → 闭眼", "三声短音 → 结束，睁眼")):
        print(label, flush=True)
        cue(i)
        time.sleep(.55)
    print("若听不到，请检查 Windows 输出设备、音量合成器中的 Python 和静音状态。")


