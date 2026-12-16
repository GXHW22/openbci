import os, socket, subprocess, time, http.client, json
from pathlib import Path

root = Path(__file__).resolve().parent
hub = root/'Hub_AC3D'
gui = root/'Official_3.3.2/application.windows64/OpenBCI_GUI'
ssid = 'OpenBCI-AC3D'
board = '192.168.4.1'

def listening():
    with socket.socket() as sock:
        sock.settimeout(.3)
        return sock.connect_ex(('127.0.0.1',10996)) == 0

def probe():
    c = http.client.HTTPConnection(board, timeout=2)
    try:
        c.connect()
        local = c.sock.getsockname()[0]
        if not local.startswith('192.168.4.'):
            raise ValueError('路由异常 '+local)
        c.request('GET','/board')
        r = c.getresponse()
        info = json.loads(r.read())
        if r.status != 200 or not isinstance(info,dict) or not any(k in info for k in ('board_type','num_channels','board_connected')):
            raise ValueError('响应不符合板卡格式')
        print('板卡响应',info)
        return local,info
    finally:
        c.close()

def main():
    if listening():
        print('请先关闭官方 GUI，再从系统托盘退出旧 OpenBCIHub。')
        input('退出后按回车继续。')
        if listening():
            raise SystemExit('旧 Hub 仍占用 10996，请从托盘退出后重试。')
    def connected():
        return ssid.encode() in subprocess.check_output(['netsh','wlan','show','interfaces'])
    if not connected():
        input('将切换至 OpenBCI-AC3D，暂时断网。按回车继续或 Ctrl+C 取消。')
        subprocess.run(['netsh','wlan','connect','name='+ssid,'ssid='+ssid],check=True)
    for _ in range(15):
        time.sleep(1)
        if connected():
            try:
                local,info=probe()
                break
            except (OSError, ValueError,http.client.HTTPException) as e:
                print('等待板卡',e)
    else:
        raise SystemExit('未连接板卡，请检查热点和供电。')
    if info.get('board_connected') is False or info.get('num_channels') == 0:
        raise SystemExit('WiFi Shield 未检测到采集板，请断电后检查连接。')
    print('本次数据回传地址',local)
    subprocess.Popen([str(hub/'OpenBCIHub.exe')],cwd=hub,env=dict(os.environ,OBCI_LOCAL=local))
    for _ in range(40):
        time.sleep(.5)
        if listening():
            break
    else:
        raise SystemExit('Hub 启动失败，请检查旧实例是否已退出。')
    log=root/'AC3D.log'
    with log.open('a',encoding='utf8') as out:
        print(time.ctime(),local,info,file=out,flush=True)
        subprocess.Popen([str(gui/'java/bin/javaw.exe'),'-Djava.library.path=lib','-cp','lib/*',
                          'jdk.nashorn.tools.Shell',str(root/'official_local.js')],cwd=gui,
                         stdout=out,stderr=out)
    print('请选 Cyton → WiFi → STATIC IP 192.168.4.1 → UDP → START SYSTEM，再点 Start Data Stream。')
    print('保持板卡热点连接。下次重连前先退出 GUI 和托盘 Hub。')

if __name__ == '__main__':
    main()
