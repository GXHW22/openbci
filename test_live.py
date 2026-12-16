from alpha_live import Dashboard, synthetic, replay, ROOT
from alpha_signal import inspect, clean
import numpy as np

def check():
    data = synthetic()
    fs = 1000
    t = np.arange(3000)/fs
    tone = np.sin(2*np.pi*50*t)
    assert np.std(clean(tone,fs)[500:-500]) < .01
    assert inspect(data[:3000],fs).quality == ["可用"]*2
    for x,label in [(data[:3000]+300*tone[:,None],"工频强"),
                    (np.zeros((3000,2)),"平线"),
                    (np.full((3000,2),190000.),"饱和"),
                    (data[:3000]*50,"大波动")]:
        assert inspect(x,fs).quality[0] == label
    ui = Dashboard("模拟",fs,data)
    ui.root.withdraw()
    ui.canvas.winfo_width=lambda:1080
    ui.canvas.winfo_height=lambda:720
    for src in [None,*sorted((ROOT/"results").glob("ALPHA_*"))]:
        if src and len(list(src.glob("*.csv"))) != 6:
            continue
        ui.data = replay(src) if src else data
        ui.restart()
        states=[]
        for step in range(450):
            ui.process(step/5)
            if step%50 == 0:
                ui.draw()
            states.append(ui.target)
        print(src,ui.status,states.count(True),states.count(False))
        if not src:
            for second in [40,55,70,85]:
                assert states[second*5] == bool(second//15%2)
        ui.process(91)
        assert ui.target is None
    ui.root.destroy()

    packets = np.column_stack([np.arange(len(data))%256,data])
    actions=[]
    ui=Dashboard("真机路径模拟",fs,read=lambda:chunk,sound=actions.append)
    ui.root.withdraw()
    for step in range(1,301):
        chunk=packets[(step-1)*200:step*200]
        ui.elapsed=step/5
        ui.process(ui.elapsed)
        if step == 15:
            ui.begin()
    ui.audio.shutdown()
    print(actions,ui.status)
    assert actions == [0,1,2] and ui.target is True
    chunk=packets[:0]
    ui.process(62)
    assert ui.target is None and ui.frame is None
    ui.root.destroy()
    print("OK")

if __name__ == "__main__":
    check()
