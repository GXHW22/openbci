"""Single-target SSVEP pilot for the 8-channel Cyton WiFi setup."""
import ctypes
import random
import time
import tkinter as tk
from datetime import datetime
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from openbci_v3_32 import BoardShim, BrainFlowInputParams, BoardIds, np
from alpha_signal import inspect, clean
from scipy.signal import welch
from ac3d import listening, probe

FS = 1000
FREQ = (12, 15)
clock = time.perf_counter


def summarize(checks):
    # Match the two 2-second Welch windows and scaling in alpha_signal.inspect.
    freq, spectra = welch(np.stack([a.wave for a in checks]), FS, nperseg=2*FS, axis=1)
    line = (freq >= 49) & (freq <= 51)
    residual = np.sqrt(.5*spectra[:, line, :].sum(axis=1)).max(axis=0)
    peaks = np.max([np.abs(a.wave).max(axis=0) for a in checks], axis=0)
    quality, stats = [], []
    for j in range(2):
        bad = sorted({a.quality[j] for a in checks} - {"可用"})
        noise = max(a.noise[j] for a in checks)
        if noise > 100 and "工频强" not in bad:
            bad.append("工频强")
        stats.append((noise, residual[j], peaks[j]))
        quality.append(f"{'/'.join(bad) or '可用'}（50 Hz 滤前 {noise:.1f} → 滤后 {residual[j]:.2f} µV RMS，滤后峰值 {peaks[j]:.1f} µV）")
    return quality, stats


def evaluate(data, details=False):
    # Six seconds, analyse the central four. Columns: time, packet, left, right.
    if not 5900 <= len(data) <= 6100 or not np.isfinite(data).all():
        return [f"数据量异常或非有限值（{len(data)} 点）"] * 2, None
    if np.any(np.diff(data[:, 1]) % 256 != 1):
        return ["包号不连续"] * 2, None
    x = data[:, 2:4]
    start = (len(x)-4000)//2
    checks = [inspect(x[i:i+3000], FS) for i in (start-500, start+1500)]
    quality, stats = summarize(checks)
    if details:
        return quality, stats
    y = clean(x, FS)[start:start+4000]
    power = abs(np.fft.rfft(y*np.hanning(len(y))[:, None], axis=0))**2
    def snr(hz):
        k = 4*hz
        neighbours = k + np.array([-5,-4,-3,-2,2,3,4,5])
        return 10*np.log10((power[k]+1e-20)/(power[neighbours].mean(axis=0)+1e-20))
    return quality, np.array([snr(f) for f in (*FREQ,24,30)])


def display(board, record):
    root = tk.Tk()
    root.title("SSVEP  |  Esc 退出")
    root.attributes("-fullscreen", True)
    canvas = tk.Canvas(root, bg="#696969", highlightthickness=0, cursor="none")
    canvas.pack(fill="both", expand=True)
    w,h = root.winfo_screenwidth(), root.winfo_screenheight()
    x,y,r = w//2,h//2,h//12
    disk = canvas.create_oval(x-r,y-r,x+r,y+r,fill="#808080",outline="")
    canvas.create_text(x,y,text="+",fill="#222222",font=("Arial",18))
    label = canvas.create_text(x,y+h//5,fill="white",font=("Microsoft YaHei",16))
    state = {"stop":False,"go":False}
    def stop(*args):
        state["stop"] = True
        canvas.itemconfigure(disk,fill="#808080")
    root.bind("<Escape>",stop)
    root.protocol("WM_DELETE_WINDOW",stop)
    root.bind("<space>",lambda e: state.update(go=True))
    flush = ctypes.windll.dwmapi.DwmFlush

    def pump():
        root.update()
        if state["stop"] or root.focus_displayof() is None:
            raise InterruptedError
        if flush() != 0:
            raise RuntimeError("显示同步失败")

    def rest(message, seconds):
        canvas.itemconfigure(label,text=message)
        canvas.itemconfigure(disk,fill="#808080")
        until = clock()+seconds
        while clock()<until:
            pump()

    try:
        root.update()
        root.focus_force()
        rest("静态测速中    ·    Esc 退出",.5)
        stamps = []
        for _ in range(90):
            pump()
            stamps.append(clock())
        dt = np.median(np.diff(stamps))
        if not .002 < dt < .018 or np.max(np.diff(stamps)) > .04:
            raise RuntimeError("刷新不稳定，请使用固定 60 Hz 或更高刷新率并关闭后台负载")
        canvas.itemconfigure(label,text="空格开始 12 / 15 Hz 闪烁实验    ·    Esc 退出")
        state["go"] = False
        while not state["go"]:
            pump()
        for n in range(1,4):
            order = [0,12,15]
            random.shuffle(order)
            for i,f in enumerate(order,1):
                rest(f"第 {n} 轮    {i} / 3    休息，随后注视中心十字",4)
                canvas.itemconfigure(label,text="")
                pump()
                board.get_board_data()
                t0 = clock()
                unix = time.time()
                frames = []
                while clock()-t0 < 6:
                    t = clock()-t0
                    v = round(128+45*np.sin(2*np.pi*f*t))
                    canvas.itemconfigure(disk,fill="#" + f"{v:02x}"*3)
                    pump()
                    frames.append((t,clock()-t0,v))
                canvas.itemconfigure(disk,fill="#808080")
                root.update_idletasks()
                gap = np.diff([0]+[a[1] for a in frames])
                valid = gap.max()<.04 and np.mean(gap>1.6*dt)<.02
                accepted = record(f"r{n}_{i}_{f}Hz", f, frames, unix, valid)
                if not accepted and valid:
                    raise RuntimeError('信号质量下降，已停止，请重新做静态检查')
                if not valid:
                    raise RuntimeError("刷新不稳定，已停止")
    finally:
        root.destroy()


def main():
    from SSVEP.monitor import Monitor
    if "--demo" in sys.argv:
        from alpha_live import synthetic
        Monitor(None, None, evaluate, FS, synthetic(FS)).run()
        return
    print("CH1 左枕区 / CH2 右枕区   Cyton WiFi 8 通道   1000 Hz")
    print("仅用配套电池，佩戴时断开 USB、充电线及其他有线供电。先关闭 GUI 和 Hub。")
    if input("已确认供电、参考和 BIAS，已连接 OpenBCI-AC3D？输入 1 做无闪烁检查：").strip() != "1":
        return
    if listening():
        raise RuntimeError("请从托盘退出 Hub 后再试")
    probe()
    params = BrainFlowInputParams()
    params.ip_address,params.ip_port = "192.168.4.1",6987
    bid = BoardIds.CYTON_WIFI_BOARD.value
    board = BoardShim(bid,params)
    rows = [BoardShim.get_timestamp_channel(bid),BoardShim.get_package_num_channel(bid)] + BoardShim.get_eeg_channels(bid)[:2]
    folder = ROOT/"results"/datetime.now().strftime("SSVEP_%Y%m%d_%H%M%S_%f")
    folder.mkdir(parents=True)
    print(folder)
    scores = {f:[] for f in (0,*FREQ)}
    def log(line):
        print(line)
        with (folder/"报告.txt").open("a",encoding="utf-8") as out:
            print(line,file=out)

    def record(name,f=None,frames=None,unix=None,valid=True,data=None):
        if data is None:
            data = board.get_board_data()[rows].T
        np.savetxt(folder/(name+".csv"),data,delimiter=",",header="unix_s,packet,ch1_uV,ch2_uV",comments="",fmt="%.8f")
        if frames is not None:
            np.savetxt(folder/(name+"_frames.csv"),frames,delimiter=",",header="request_s,flush_s,gray",comments="",fmt="%.7f")
            log(f"开始约 {unix:.6f}  帧数 {len(frames)}  刷新检查 {valid}")
        q,s = evaluate(data)
        log(f"{name}\n  CH1 左 {q[0]}\n  CH2 右 {q[1]}")
        ok = valid and all(v.startswith("可用") for v in q)
        if ok and f is not None:
            scores[f].append(s)
            for hz,pair in zip((12,15,24,30),s):
                log(f"  {hz} Hz 邻频信噪比 dB  左 {pair[0]:.1f}  右 {pair[1]:.1f}")
        return ok

    board.prepare_session()
    try:
        board.start_stream()
        try:
            check = Monitor(lambda: board.get_board_data()[rows].T, record, evaluate, FS)
            if not check.run():
                return
            display(board,record)
            log("各条件信噪比中位数 dB（左 / 右），仅供探索")
            for j,f in enumerate(FREQ):
                for cond in (0,12,15):
                    a = scores[cond]
                    if a:
                        pair = np.median(a,axis=0)[j]
                        log(f"读数 {f} Hz | 刺激 {cond} Hz | 有效 {len(a)}/3 | {pair[0]:.1f} / {pair[1]:.1f}")
                    else:
                        log(f"读数 {f} Hz | 刺激 {cond} Hz | 无有效段")
        finally:
            board.stop_stream()
    finally:
        board.release_session()


def launch():
    try:
        main()
    except (InterruptedError,KeyboardInterrupt):
        print("已停止，保留已完成段。")
    except Exception as e:
        print("实验中止：",e)



if __name__ == "__main__":
    launch()
