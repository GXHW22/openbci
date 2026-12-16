import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from alpha_live import Dashboard, synthetic, live, ROOT
from live_log import playback
from sounds import audition, cue
from brainflow.board_shim import BoardShim, BoardIds, BrainFlowInputParams


def play():
    print("先退出官方 GUI 和 Hub，连接 OpenBCI-AC3D 热点。")
    print("仅使用配套电池，佩戴时禁止充电或连接有线设备。")
    print("O1 接 1N，O2 接 2N，两个耳夹分别接 SRB2、BIAS。")
    print("本次原始双通道数据和识别记录将自动保存在本文件夹的 results 内。")
    params = BrainFlowInputParams()
    params.ip_address = "192.168.4.1"
    params.ip_port = 6987
    board = BoardIds.CYTON_WIFI_BOARD
    if input("8 通道按回车，装有 Daisy 扩展板输入 16 > ").strip() == "16":
        board = BoardIds.CYTON_DAISY_WIFI_BOARD
    audition()
    print("信号可用后按空格校准。一声睁眼，两声闭眼，三声后自由练习。")
    if input("确认接线、供电且听清提示，输入 OK 开始 > ").strip().upper() == "OK":
        live(board.value, params, cue)


if __name__ == "__main__":
    BoardShim.disable_board_logger()
    while True:
        try:
            print("\n脑控小球    |    闭眼上升 · 睁眼下降 · Esc 返回")
            print("1  真机练习    2  模拟演示    3  最近回放    4  声音测试    0  退出")
            choice = input("请选择，直接回车体验模拟演示 > ").strip()
            if choice == "0":
                break
            if choice == "1":
                play()
            elif choice in ("", "2"):
                Dashboard("模拟演示", 1000, synthetic()).run()
            elif choice == "3":
                playback(ROOT/"results")
            elif choice == "4":
                audition()
        except (KeyboardInterrupt, EOFError):
            break
        except Exception as error:
            print("运行未完成",error)
            print("真机连接失败时请检查热点、板卡供电及其他采集程序。")
