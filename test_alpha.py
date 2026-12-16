from openbci_v3_32 import assess, np

fs = 1000
t = np.arange(15*fs) / fs
base = np.zeros((len(t), 10))
base[:, 2:4] = 6 * np.sin(2*np.pi*10*t[:, None])
result = assess([base, base*2]*3, fs, 15, True)
print(result)
assert "4.00" in result and "观察到" in result
assert "不确定" in assess([base]*6, fs, 15, True)
assert "质量不足" in assess([base, base*0]*3, fs, 15, True)
assert "质量不足" in assess([base, base[:5000]]*3, fs, 15, True)
assert "质量不足" in assess([base, base*60]*3, fs, 15, True)
print("OK")
