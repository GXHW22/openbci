import csv
from collections import Counter
from datetime import datetime
import numpy as np


class LiveLog:
    def __init__(self, base, fs):
        self.folder = base / datetime.now().strftime("LIVE_%Y%m%d_%H%M%S_%f")
        self.folder.mkdir(parents=True)
        self.fs = fs
        self.total = 0
        self.counts = Counter()
        self.usable = [0, 0]
        self.channels = set()

    def __enter__(self):
        print("实时记录目录", self.folder)
        self.raw = (self.folder/"raw.csv").open("w", encoding="ascii", newline="")
        self.raw.write("unix_s,packet,O1_uV,O2_uV\n")
        self.events = (self.folder/"frames.csv").open("w", encoding="utf-8-sig", newline="")
        self.writer = csv.writer(self.events)
        self.writer.writerow("seconds,samples,fs,status,channel,estimate,ball,O1_quality,O2_quality,O1_noise,O2_noise,O1_alpha,O2_alpha".split(","))
        return self

    def append(self, data):
        if len(data):
            np.savetxt(self.raw, data, delimiter=",", fmt=["%.6f","%d","%.6f","%.6f"])
            self.total += len(data)
            self.raw.flush()
        return data[:,1:]

    def log(self, ui):
        frame = ui.frame
        ch = ui.decoder.channel
        name = "" if ch is None else f"O{ch+1}"
        if name:
            self.channels.add(name)
        action = "暂停" if ui.target is None else ("闭眼" if ui.target else "睁眼")
        self.counts[action] += 1
        metrics = [""]*6
        if frame is not None:
            metrics = [*frame.quality,*frame.noise,*frame.power]
            for i in range(2):
                self.usable[i] += int(frame.quality[i]=="可用")
        self.writer.writerow([round(ui.elapsed,4),self.total,self.fs,ui.status,name,action,ui.ball,*metrics])
        self.events.flush()

    def __exit__(self, kind, err, tb):
        self.raw.close()
        self.events.close()
        n = sum(self.counts.values())
        report = [
            "实时小球记录" + ("（中断）" if kind else ""),
            f"{self.fs} Hz，共 {self.total} 点，折合 {self.total/self.fs:.1f} 秒采样",
            "曾通过校准的通道 " + ("、".join(sorted(self.channels)) or "无"),
            f"全部 {n} 帧中，O1 可用 {self.usable[0]} 帧，O2 可用 {self.usable[1]} 帧",
            f"估计睁眼 {self.counts['睁眼']} 帧，闭眼 {self.counts['闭眼']} 帧，等待、校准或暂停 {self.counts['暂停']} 帧",
            "自由练习没有实际动作标签，不能据此计算识别准确率。"]
        (self.folder/"报告.txt").write_text("\n".join(report),encoding="utf-8-sig")
        print("\n".join(report))


def playback(base):
    from alpha_live import Dashboard
    for path in sorted(base.glob("LIVE_*/frames.csv"), reverse=True):
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r.get("O2_alpha") is not None]
        if rows and int(rows[-1]["samples"]):
            break
    else:
        print("没有可回放的实时记录")
        return
    fs = int(rows[0]["fs"])
    times = np.array([float(r["seconds"]) for r in rows])
    raw = np.loadtxt(path.with_name("raw.csv"), delimiter=",", skiprows=1,
                     usecols=(2,3), max_rows=int(rows[-1]["samples"]), ndmin=2)

    class Replay(Dashboard):
        def process(self, t):
            from alpha_signal import inspect
            if t > times[-1]+.25:
                self.status = "播放结束    ·    空格重新播放"
                self.target = None
                return
            r = rows[max(0,times.searchsorted(t,side="right")-1)]
            end = int(r["samples"])
            self.frame = inspect(raw[end-3*fs:end],fs) if r["O1_quality"] and end>=3*fs else None
            self.status = r["status"]
            self.decoder.channel = int(r["channel"][1])-1 if r["channel"] else None
            self.target = {"睁眼":False,"闭眼":True}.get(r["estimate"])
            self.ball = float(r["ball"])
            self.trail = (self.trail+[self.target])[-100:]

    Replay("实时回放  "+path.parent.name[5:20],fs,raw).run()
