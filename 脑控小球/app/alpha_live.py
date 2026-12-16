"""Live viewer and feedback exercise. Replay never uses file labels to drive feedback."""
import time
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from pathlib import Path
import numpy as np
from alpha_signal import Decoder, inspect

BG, PANEL, TEXT, MUTED = "#081523", "#102337", "#eef7ff", "#a3bcd0"
MINT, BLUE, GOLD = "#53e6ba", "#72baff", "#ffc274"
ROOT = Path(__file__).resolve().parent.parent


def replay(folder):
    files = sorted(folder.glob("*.csv"))
    if len(files) != 6:
        raise ValueError("回放需要六段睁闭眼数据")
    return np.vstack([np.loadtxt(p, delimiter=",", skiprows=1, usecols=(2,3)) for p in files])


def synthetic(fs=1000):
    t = np.arange(90*fs) / fs
    amp = np.where((t//15)%2, 19, 5)
    x = amp*np.sin(2*np.pi*10*t) + 22*np.sin(2*np.pi*50*t)
    return x[:,None]*[1,.8] + np.random.default_rng(10).normal(0,4,(len(t),2))


class Dashboard:
    def __init__(self, source, fs, data=None, read=None, sound=None, recorder=None):
        self.recorder = recorder
        self.source, self.fs, self.data = source, fs, data
        self.read, self.sound = read, sound
        self.audio = ThreadPoolExecutor(max_workers=1)
        self.playing = None
        self.root = tk.Tk()
        self.root.title("OpenBCI   /   枕区 α 波实验     ·     "+source)
        self.root.configure(bg=BG)
        self.root.geometry("1080x720")
        self.root.minsize(830,590)
        self.canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.root.bind("<Escape>", lambda e:self.root.destroy())
        self.root.bind("<space>", self.begin)
        self.frame = None
        self.ball = .5
        self.target = None
        self.trail = []
        self.buffer = np.empty((0,2))
        self.last_packet = None
        self.restart()

    def restart(self):
        self.clock = self.last_data = time.monotonic()
        self.decoder = Decoder()
        self.phase = -1
        self.status = "等待连续 3 秒信号"
        self.last_analysis = -1
        self.elapsed = 0
        self.target = self.frame = None
        self.trail.clear()
        self.cal = 0 if self.data is not None else None

    def begin(self, event=None):
        if self.data is not None:
            self.restart()
        elif self.cal is None and self.frame is not None:
            if "可用" not in self.frame.quality:
                self.status = "请先改善接触，至少一通道可用后按空格"
                return
            self.cal = self.elapsed
            self.phase = -1
            self.decoder = Decoder()
            self.target = None
            self.trail.clear()

    def process(self, t):
        if self.playing is not None and self.playing.done():
            self.playing.result()
            self.playing = None
        if self.data is not None:
            end = min(int(t*self.fs),len(self.data))
            self.buffer = self.data[max(0,end-3*self.fs):end]
            if end == len(self.data):
                self.target = None
                self.status = "播放结束    ·    空格重新播放"
                return
        else:
            new = self.read()
            if len(new):
                seq = new[:,0]
                steps = np.diff(seq,prepend=self.last_packet if self.last_packet is not None else seq[0]-1)
                gaps = np.flatnonzero(steps % 256 != 1)
                if len(gaps) or self.clock+t-self.last_data > .8:
                    self.buffer = np.empty((0,2))
                    if len(gaps):
                        new = new[gaps[-1]:]
                self.last_packet = seq[-1]
                self.last_data = self.clock+t
                self.buffer = np.vstack([self.buffer,new[:,1:]])[-3*self.fs:]
            elif self.clock+t-self.last_data > .8:
                self.buffer = np.empty((0,2))
            if len(self.buffer) < 3*self.fs:
                self.target = self.frame = None
                self.decoder.reset_state()
                if self.cal is not None:
                    self.cal = None
                    self.decoder = Decoder()
                self.status = "等待连续 3 秒信号    ·    请检查数据流"
                return
        if len(self.buffer) < 3*self.fs:
            return
        self.frame = f = inspect(self.buffer, self.fs)
        if self.cal is not None:
            age = t-self.cal
            phase = min(2,int(age//15))
            if phase != self.phase:
                self.phase = phase
                if self.sound:
                    self.playing = self.audio.submit(self.sound,phase)
            if phase < 2:
                self.status = "校准   "+("睁眼看屏幕" if phase==0 else "轻闭双眼")+f"    {15-int(age%15)} 秒"
                if age%15 >= 5:
                    self.decoder.learn(phase,f)
                return
            self.cal = None
            if not self.decoder.fit():
                self.status = "校准未通过    ·    检查接触与噪声后重试"
                return
        if self.decoder.channel is None:
            if self.phase == -1:
                self.status = "按空格校准    ·    一声睁眼，两声闭眼，三声后自由练习"
            return
        self.target = self.decoder.update(f)
        if self.target is None:
            self.status = "识别暂停    ·    信号不稳或处在两种状态之间"
        else:
            self.status = "估计闭眼    ↑ 上升" if self.target else "估计睁眼    ↓ 下降"
        self.trail.append(self.target)
        self.trail = self.trail[-100:]

    def draw(self):
        c = self.canvas
        c.delete("all")
        s = min(c.winfo_width()/1080,c.winfo_height()/720)
        if s < .1:
            return
        def text(x,y,v,size=14,color=TEXT,anchor="w",bold=False):
            c.create_text(x,y,text=v,anchor=anchor,fill=color,
                          font=("Microsoft YaHei UI",-max(9,int(size*s)),"bold" if bold else "normal"))
        def box(x,y,u,v,col=PANEL):
            c.create_rectangle(x,y,u,v,fill=col,width=0)
        def line(*coords,col="#284057",w=1):
            c.create_line(*coords,fill=col,width=w)
        text(25,34,"OpenBCI    /    枕区 α 波",23,bold=True)
        text(1054,34,self.source+f"     ·     {self.fs} Hz     ·     {int(self.elapsed)} s",15,MINT,"e")
        box(24,68,1056,127)
        text(45,97,self.status,19,GOLD if self.target is None else MINT,bold=True)
        text(1036,97,"50 Hz 陷波已启用",14,MUTED,"e")
        box(24,145,710,395)
        box(24,410,710,655)
        box(726,145,1056,655)
        text(45,169,"双通道波形",17,bold=True)
        text(689,169,"2–35 Hz   /   最近 2 秒   /   自动缩放",13,MUTED,"e")
        text(45,435,"功率谱   ·   dB re 1 µV²/Hz",16,bold=True)
        text(689,435,"阴影为 α 频段 8–12 Hz",13,MUTED,"e")
        box(206,464,267,618,"#20465a")
        for v in range(-40,61,20):
            yy=618-(v+40)*1.54
            line(85,yy,690,yy)
            text(74,yy,str(v),11,MUTED,"e")
        for h in range(0,41,5):
            text(85+h*15.125,635,str(h),12,MUTED,"center")
        f = self.frame
        for i,col in enumerate([MINT,BLUE]):
            y=200+i*98
            text(44,y,"O"+str(i+1),16,col,bold=True)
            line(45,y+47,690,y+47)
            if f is None:
                continue
            q = f.quality[i]
            text(86,y,q,14,MINT if q=="可用" else GOLD)
            text(185,y,f"工频 {f.noise[i]:.1f} µV RMS      α {f.power[i]:.1f} µV²",13,MUTED)
            wave=f.wave[:,i]
            peak=max(10,np.max(abs(wave)))
            text(687,y,f"±{peak:.0f} µV",13,col,"e")
            idx=np.linspace(0,len(wave)-1,640).astype(int)
            pts=np.column_stack([np.linspace(45,690,640),y+47-wave[idx]*33/peak])
            line(*pts.ravel(),col=col,w=1.3)
            db=np.clip(10*np.log10(f.psd[:,i]+1e-12),-40,60)
            line(*np.column_stack([np.linspace(85,690,81),618-(db+40)*1.54]).ravel(),col=col,w=2)
        text(750,172,"小球反馈",18,bold=True)
        ch=self.decoder.channel
        text(1034,172,"待校准" if ch is None else f"使用 O{ch+1}",14,MUTED,"e")
        text(891,215,"闭眼   /   α 增强",15,MINT,"center")
        line(891,252,891,500)
        for y in [252,314,376,438,500]:
            line(855,y,927,y)
        y=500-self.ball*248
        for r,color in [(36,"#193e51"),(26,"#256674"),(20,MUTED if self.target is None else MINT)]:
            c.create_oval(891-r,y-r,891+r,y+r,fill=color,width=0)
        text(891,546,"睁眼   /   α 减弱",15,BLUE,"center")
        text(751,584,"近期识别    上 · 闭眼     下 · 睁眼",13,MUTED)
        for i,val in enumerate(self.trail):
            x=1030-(len(self.trail)-i)*2.8
            y=622 if val is None else 609 if val else 635
            box(x,y,x+2.5,y+6,MUTED if val is None else MINT if val else BLUE)
        hint="信号质量仅作接触参考，非阻抗测量    ·    工频值取自滤波前"
        if f is not None:
            if "饱和" in f.quality or "平线" in f.quality:
                hint="饱和或平线    ·    结束采集，断电检查对应电极和耳夹接线"
            elif max(f.noise)>100:
                hint="滤波前工频偏强    ·    远离电源适配器，检查耳夹和电极接触"
            elif "大波动" in f.quality:
                hint="波动过大    ·    放松下颌、保持头部静止，检查电极是否松动"
        text(26,685,hint,14,MUTED)
        text(1054,685,"空格  "+("重新播放" if self.data is not None else "重新校准")+"     /     Esc  退出",14,TEXT,"e")
        c.scale("all",0,0,s,s)

    def tick(self):
        self.elapsed = time.monotonic()-self.clock
        if self.elapsed-self.last_analysis >= .2:
            self.last_analysis=self.elapsed
            self.process(self.elapsed)
            if self.recorder is not None:
                self.recorder.log(self)
        if self.target is not None:
            self.ball += (float(self.target)-self.ball)*.095
        self.draw()
        self.root.after(40,self.tick)

    def run(self):
        errors=[]
        def failure(kind,error,tb):
            errors.append(error)
            self.root.destroy()
        self.root.report_callback_exception=failure
        self.root.after(20,self.tick)
        self.root.mainloop()
        self.audio.shutdown(wait=False)
        if errors:
            raise errors[0]


def live(board_id, params, sound):
    from brainflow.board_shim import BoardShim
    fs=BoardShim.get_sampling_rate(board_id)
    from live_log import LiveLog
    rows=[BoardShim.get_timestamp_channel(board_id),BoardShim.get_package_num_channel(board_id)]+BoardShim.get_eeg_channels(board_id)[:2]
    board=BoardShim(board_id,params)
    board.prepare_session()
    try:
        board.start_stream()
        try:
            with LiveLog(ROOT/"results",fs) as log:
                def read():
                    return log.append(board.get_board_data()[rows].T)
                Dashboard("真机监测 · 本地记录中",fs,read=read,sound=sound,recorder=log).run()
                read()
        finally:
            board.stop_stream()
    finally:
        board.release_session()
