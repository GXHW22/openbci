# OpenBCI V3-32 · Windows x64

包含波形监测、α 波练习、脑控小球、SSVEP 实验和官方 GUI 3.3.2。请保留整个目录结构，启动器共用随附的 Python 3.12 和依赖库。

## 下载与试运行

在 PowerShell 中运行以下命令，也可以用网页上的 Code → Download ZIP 下载后完整解压。

```powershell
git clone https://github.com/GXHW22/openbci.git
cd openbci
.\Start_OpenBCI.cmd
```

先选 1 测试模拟采集，选 7 体验波形和小球。无需连接设备或安装 Python。回放需要先在本机生成记录。

| 入口 | 说明 |
| --- | --- |
| Start_OpenBCI.cmd | [快速上手和硬件配置](先读我.txt) |
| 脑控小球/启动脑控小球.cmd | [独立小球玩法](脑控小球/玩法说明.txt) |
| Start_SSVEP.cmd | [实验说明](SSVEP/SSVEP说明.txt)，含闪烁刺激，请先阅读 |
| Start_Official_GUI.cmd | 启动随附的 Hub 和官方 GUI |

连接脚本预设热点为 OpenBCI-AC3D。若设备名称不同，请先手动连接自己的热点，按说明配置。正式使用前请阅读设备手册及安全注意事项。

## 更新

在克隆目录运行 `git pull --ff-only`。实验记录、GUI 的 SavedData、日志和缓存已加入 Git 忽略列表。官方 GUI 已解压放在 Official_3.3.2 中。
