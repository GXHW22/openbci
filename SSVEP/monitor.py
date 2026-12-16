"""Non-flashing rolling quality check. Demo never opens the stimulus."""
import tkinter as tk
from tkinter import messagebox
from time import monotonic
import numpy as np
from alpha_live import BG, PANEL, TEXT, MUTED, MINT, BLUE, GOLD
from alpha_signal import inspect


class Monitor:
    def __init__(self, read, save, evaluate, fs, demo=None):
        self.read, self.save, self.evaluate, self.fs = read, save, evaluate, fs
        self.demo = demo
        self.root = r = tk.Tk()
        r.title("OpenBCI   /   SSVEP    ·    枕区信号检测")
        r.geometry("1080x720")
        r.minsize(840,560)
        self.c = tk.Canvas(r, bg=BG, highlightthickness=0)
        self.c.pack(fill="both",expand=True)
        self.buf = np.empty((0,4))
        self.started = self.last = monotonic()
        self.index = self.count = 0
        self.note = ""
        self.confirming = self.accepted = self.ready = False
        self.error = None
        r.bind("<Escape>", self.exit)
        r.protocol("WM_DELETE_WINDOW",self.exit)
        r.bind("<space>",self.proceed)
        r.bind("<s>",self.snapshot)
        self.c.bind("<Button-1>",self.click)

    def exit(self,*_):
        self.root.destroy()

    def click(self,e):
        x,y = e.x/self.scale,e.y/self.scale
        if 587 <= y <= 635:
            if 735 <= x <= 863:
                self.snapshot()
            elif 875 <= x <= 1035:
                self.proceed()

    def snapshot(self,*_):
        if self.save and len(self.buf)==6*self.fs:
            self.count += 1
            self.save(f"check_{self.count}",data=self.buf)
            self.note = f"已保存第 {self.count} 段"

    def proceed(self,*_):
        if self.confirming or not self.ready or self.demo is not None or monotonic()-self.last > .8:
            return
        self.confirming = True
        confirmed = messagebox.askokcancel("确认参加闪烁实验",
                "下一步有 12 / 15 Hz 闪烁，可能诱发癫痫发作。\n有癫痫、光敏史、闪光不适或风险不明请取消。\n避免他人看到，任何不适立即按 Esc 退出。\n\n确认继续？测速后还需按空格才开始。",
                default="cancel",parent=self.root)
        self.confirming = False
        if confirmed and self.ready and monotonic()-self.last <= .8:
            self.snapshot()
            self.accepted = True
            self.exit()

    def update_buffer(self):
        now = monotonic()
        if self.demo is None:
            chunk = self.read()
        else:
            end = int((now-self.started)*self.fs)
            ids = np.arange(self.index,end)
            chunk = np.column_stack((ids/self.fs,ids%256,self.demo[ids%len(self.demo)]))
            self.index = end
        if now-self.last > .8:
            self.buf = self.buf[:0]
            self.note = "数据流中断，等待恢复"
        if len(chunk):
            self.last = now
            prev = self.buf[-1,1] if len(self.buf) else chunk[0,1]-1
            gaps = np.flatnonzero(np.diff(chunk[:,1],prepend=prev)%256 != 1)
            if len(gaps) or not np.isfinite(chunk).all():
                self.buf = self.buf[:0]
                self.note = "数据不连续，重新收集"
                chunk = chunk[gaps[-1]:] if np.isfinite(chunk).all() else chunk[:0]
            self.buf = np.vstack((self.buf,chunk))[-6*self.fs:]
            if len(self.buf)==6*self.fs and self.note.startswith("数据"):
                self.note = ""
        return len(self.buf)==6*self.fs

    def tick(self):
        try:
            full = self.update_buffer()
            frame = inspect(self.buf[:,2:],self.fs) if len(self.buf)>=3*self.fs else None
            q,stats = self.evaluate(self.buf,details=True) if full else ([],[])
            self.ready = full and all(v.startswith("可用") for v in q)
            if full and self.save and not self.count:
                self.snapshot()
            self.draw(frame,q,stats)
            self.root.after(200,self.tick)
        except Exception as e:
            self.error = e
            self.exit()

    def run(self):
        self.root.after(30,self.tick)
        self.root.mainloop()
        if self.error:
            raise self.error
        return self.accepted

    def draw(self,frame,q,stats):
        c = self.c
        c.delete("all")
        self.scale = s = min(c.winfo_width()/1080,c.winfo_height()/720)
        def txt(x,y,t,n=14,col=TEXT,anchor="w",bold=False):
            c.create_text(x,y,text=t,anchor=anchor,fill=col,
                          font=("Microsoft YaHei UI",-max(8,round(n*s)),"bold" if bold else "normal"))
        def box(x,y,u,v,col=PANEL):
            c.create_rectangle(x,y,u,v,fill=col,width=0)
        def line(*coords,col="#29435b",width=1):
            c.create_line(*coords,fill=col,width=width)
        def plot(xs,ys,col):
            line(*np.column_stack((xs,ys)).ravel(),col=col,width=1.6)
        demo = self.demo is not None
        txt(26,35,"OpenBCI   /   SSVEP    枕区信号检测",22,bold=True)
        txt(1052,35,("模拟数据" if demo else "Cyton WiFi")+"    ·    1000 Hz    ·    无闪烁",15,MINT,"e")
        box(24,70,1056,128)
        title = f"正在收集连续信号    {len(self.buf)/self.fs:.1f} / 6 秒"
        if q:
            title = "双通道可用" if self.ready else "信号未通过    ·    正在自动复测"
        txt(44,98,title,18,MINT if self.ready else GOLD,bold=True)
        txt(1034,98,"50 Hz 陷波已开启    /    2–35 Hz 带通",14,MUTED,"e")
        box(24,144,693,395)
        box(24,411,693,654)
        box(710,144,1056,654)
        txt(44,170,"双通道波形",17,bold=True)
        txt(672,170,"最近 2 秒    ·    分通道自动缩放",13,MUTED,"e")
        txt(44,437,"功率谱    /    dB re 1 µV²/Hz",16,bold=True)
        txt(672,437,"目标频率 12、15 Hz",13,GOLD,"e")
        for v in range(-40,61,20):
            yy = 615-(v+40)*1.38
            line(79,yy,669,yy)
            txt(68,yy,str(v),11,MUTED,"e")
        for hz in range(0,41,5):
            txt(79+14.75*hz,633,str(hz),12,MUTED,"center")
        for hz in (12,15):
            x = 79+14.75*hz
            line(x,475,x,615,col=GOLD)
            txt(x,464,str(hz),11,GOLD,"center")
        txt(735,170,"6 秒质量检查",17,bold=True)
        txt(1033,170,"自动更新",13,MUTED,"e")
        for i,col in enumerate((MINT,BLUE)):
            y=205+i*96
            name=("CH1  左枕","CH2  右枕")[i]
            txt(45,y,name,15,col,bold=True)
            line(45,y+46,671,y+46)
            if frame:
                w=frame.wave[:,i]
                peak=max(10,np.abs(w).max())
                txt(671,y,f"±{peak:.0f} µV",13,col,"e")
                plot(np.linspace(45,671,len(w)),y+46-34*w/peak,col)
                db=np.clip(10*np.log10(frame.psd[:,i]+1e-12),-40,60)
                plot(np.linspace(79,669,len(db)),615-(db+40)*1.38,col)
            y=216+164*i
            txt(735,y,name,15,col,bold=True)
            status=q[i].split("（")[0] if q else "等待信号"
            txt(1032,y,status,14,MINT if status=="可用" else GOLD,"e",True)
            for k,(label,limit) in enumerate((("滤前工频",100),("滤后工频",None),("滤后峰值",150))):
                yy=y+35+k*33
                txt(735,yy,label,14,MUTED)
                if stats:
                    v=stats[i][k]
                    unit="µV RMS" if k<2 else "µV"
                    txt(1032,yy,f"{v:.2f} {unit}",14,GOLD if limit and v>limit else TEXT,"e")
                else:
                    txt(1032,yy,"—",14,MUTED,"e")
            line(735,y+132,1032,y+132)
        txt(735,537,"滤前工频 ≤ 100 µV RMS",13,MUTED)
        txt(735,560,"滤后峰值 ≤ 150 µV",13,MUTED)
        for x,u,label,enabled in [(735,863,"保存  S",bool(q)),(875,1035,"继续  空格",self.ready)]:
            active=enabled and not demo
            box(x,587,u,635,MINT if active and x==875 else "#21425c" if active else "#192f44")
            txt((x+u)/2,611,label,15,BG if active and x==875 else TEXT if active else MUTED,"center",True)
        hint="睁眼静坐，放松下颌    ·    调整接线前请退出、移除电极并断电"
        if any("工频强" in v for v in q):
            hint="远离电源线和适配器，检查参考、BIAS 与头皮接触"
        if demo:
            hint="模拟预览    ·    不能用于判断真实电极质量或启动刺激"
        txt(25,685,hint,14,MUTED)
        txt(1053,685,self.note+"     Esc 退出",14,MUTED,"e")
        c.scale("all",0,0,s,s)
