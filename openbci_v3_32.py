import sys
import time
import winsound
import io
import wave
from pathlib import Path
from datetime import datetime
from ipaddress import IPv4Address

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "vendor"))
import numpy as np
from scipy.signal import welch
from alpha_signal import clean
from brainflow.board_shim import BoardShim, BrainFlowInputParams, BoardIds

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


def export_track():
    track = np.zeros(97*RATE, dtype="<i2")
    for i in range(7):
        offset = (5+15*i)*RATE
        samples = cue_samples(i%2 if i < 6 else 2)
        track[offset:offset+len(samples)] = samples
    (ROOT / "Alpha_90s.wav").write_bytes(wav_bytes(track))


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


def assess(data, fs, seconds, experiment):
    good = len(data) == (6 if experiment else 1)
    powers = []
    lines = []
    for i, block in enumerate(data):
        ratio = len(block) / (fs * seconds)
        label = ("睁眼", "闭眼")[i % 2] if experiment else "连接"
        lines.append(f"{i+1} {label}  {len(block)} 点，预期点数的 {ratio:.1%}")
        if not .95 <= ratio <= 1.05:
            good = False
            continue
        if not experiment:
            continue
        # Skip the transition and trim the end before estimating band power.
        x = block[2*fs:-fs, 2:4]
        y = clean(x, fs)
        f, psd = welch(y, fs, nperseg=2*fs, axis=0)
        power = psd[(f >= 8) & (f <= 12)].sum(axis=0) * (f[1]-f[0])
        powers.append(power)
        lines.append(f"  O1 / O2 的 α 功率 (µV²)  {power[0]:.2f} / {power[1]:.2f}")
        if (not np.isfinite(x).all() or np.any(np.abs(x) > 185000)
                or np.any(y.std(axis=0) < .3) or np.max(np.abs(y)) > 150):
            lines.append("  疑似平线、饱和或运动干扰")
            good = False
    if not good:
        lines.append("数据质量不足，请检查采样率、连接或电极后重测。")
    elif not experiment:
        lines.append("短时数据量正常。此项仅检查数据流。")
    else:
        p = np.array(powers)
        ratios = p[1::2] / np.maximum(p[::2], 1e-12)
        for i, r in enumerate(ratios):
            lines.append(f"第 {i+1} 轮闭眼/睁眼功率比    O1 {r[0]:.2f}    O2 {r[1]:.2f}")
        if np.any((ratios >= 1.5).sum(axis=0) >= 2):
            lines.append("观察到可重复的闭眼 α 增强，支持枕区信号可用。")
        else:
            lines.append("未见稳定增强，结果不确定。建议检查接触并放松重测。")
    return "\n".join(lines)


def record(board_id, params, experiment, demo, external=False):
    fs = BoardShim.get_sampling_rate(board_id)
    channels = BoardShim.get_eeg_channels(board_id)
    rows = [BoardShim.get_timestamp_channel(board_id),
            BoardShim.get_package_num_channel(board_id)] + channels
    board = BoardShim(board_id, params)
    blocks = []
    seconds = 15 if experiment else 5
    print("正在连接…", fs, "Hz")
    board.prepare_session()
    try:
        board.start_stream()
        try:
            time.sleep(2)
            if not board.get_board_data_count():
                raise RuntimeError("没有数据，请检查板卡供电和网络。")
            if experiment:
                if external:
                    input("请同时按下手机播放和电脑回车。5 秒后开始第一段。")
                    time.sleep(5)
                else:
                    print("即将开始，一声睁眼，两声闭眼。")
                    time.sleep(2)
            board.get_board_data()
            start = time.monotonic()
            for i in range(6 if experiment else 1):
                if experiment:
                    print(f"第 {i//2+1}/3 轮", "闭眼" if i%2 else "睁眼", "15 秒")
                    if not external:
                        cue(i%2)
                time.sleep(max(0, start + seconds*(i+1) - time.monotonic()))
                block = board.get_board_data()[rows].T
                blocks.append(block)
                print("收到", len(block), "点")
                if len(block) == 0:
                    break
            if experiment:
                print("结束，请睁眼")
                if not external:
                    cue(2)
        finally:
            board.stop_stream()
    finally:
        board.release_session()
    mode = "SIM" if demo else ("ALPHA" if experiment else "LINK")
    folder = ROOT / "results" / (mode + datetime.now().strftime("_%Y%m%d_%H%M%S_%f"))
    folder.mkdir(parents=True)
    header = "unix_s,packet," + ",".join(f"ch{i+1}_uV" for i in range(len(channels)))
    for i, block in enumerate(blocks):
        name = ("open", "closed")[i%2] if experiment else mode
        np.savetxt(folder / f"{i+1}_{name}.csv", block, delimiter=",",
                   header=header, comments="", fmt="%.6f")
    info = "模拟数据，未测试硬件" if demo else f"真机模式  Board ID {board_id}"
    report = f"{info}  {fs} Hz\n" + assess(blocks, fs, seconds, experiment)
    print(report, "\n保存位置", folder)
    (folder / "报告.txt").write_text(report, encoding="utf-8-sig")


def main():
    print("OpenBCI V3-32   |   Cyton + WiFi Shield")
    print("1  软件自测（模拟）   2  真机连接测试（不佩戴）   3  睁闭眼实验   4  试听提示音   0  退出")
    print("5  实时波形与小球（真机）   6  回放最近实验   7  小球演示（模拟）")
    print("8  回放最近一次真机小球记录")
    choice = input("选择 [1] > ").strip() or "1"
    if choice == "8":
        from live_log import playback
        playback(ROOT/"results")
        return
    params = BrainFlowInputParams()
    external = False
    if choice == "4":
        audition()
        return
    if choice == "1":
        record(BoardIds.SYNTHETIC_BOARD.value, params, False, True)
        return
    if choice == "0":
        raise SystemExit
    if choice in ("6", "7"):
        from alpha_live import Dashboard, replay, synthetic
        if choice == "7":
            Dashboard("模拟演示", 1000, synthetic()).run()
        else:
            folders = sorted((ROOT/"results").glob("ALPHA_*"), reverse=True)
            folder = next((p for p in folders if len(list(p.glob("*.csv"))) == 6), None)
            if folder is None:
                print("未找到完整实验")
                return
            Dashboard("回放  "+folder.name[6:21], 1000, replay(folder)).run()
        return
    if choice not in ("2", "3", "5"):
        return
    print("先连接 OpenBCI-XXXX 热点。仅使用配套电池，佩戴时禁止充电或接有线设备。")
    addr = IPv4Address(input("WiFi Shield 地址 [192.168.4.1] > ").strip() or "192.168.4.1")
    if not addr.is_private or addr.is_loopback or addr.is_unspecified:
        raise ValueError("请填写板卡的局域网地址")
    params.ip_address = str(addr)
    params.ip_port = 6987
    count = input("通道数 [8]，仅装有 Daisy 扩展时输入 16 > ").strip() or "8"
    board_id = {"8": BoardIds.CYTON_WIFI_BOARD, "16": BoardIds.CYTON_DAISY_WIFI_BOARD}[count]
    if choice == "5":
        from alpha_live import live
        print("本次将自动保存 O1、O2 原始数据、校准和识别状态到本机 results/LIVE_*。")
        print("O1 接 1N，O2 接 2N，耳夹分别接 SRB2 和 BIAS。校准时一声睁眼，两声闭眼，三声结束。")
        audition()
        if input("确认仅电池供电、接线正确且听清提示，输入 OK 进入监测 > ").strip().upper() == "OK":
            live(board_id.value, params, cue)
        return
    if choice == "3":
        print("确认已通过连接测试，O1 接 1N、O2 接 2N，耳夹分别接 SRB2 和 BIAS。")
        external = input("回车使用电脑提示音，输入 P 使用手机播放 Alpha_90s.wav > ").strip().upper() == "P"
        if external:
            print("请先在手机试听并归零暂停。一声睁眼，两声闭眼，三声结束。等连接成功再播放。")
        else:
            audition()
        if input("确认仅电池供电、接线正确且听清提示，输入 OK 开始 > ").strip().upper() != "OK":
            return
    record(board_id.value, params, choice == "3", False, external)


if __name__ == "__main__":
    BoardShim.disable_board_logger()
    while True:
        try:
            main()
        except (KeyboardInterrupt, EOFError):
            break
        except Exception as e:
            print("未完成", e, "\n检查热点、通道数、固件兼容性及端口 6987，关闭其他采集程序。")
        try:
            if input("回车返回菜单，输入 0 退出 > ").strip() == "0":
                break
        except (EOFError, KeyboardInterrupt):
            break
