# ============================================================
# 第二部分 Day03 任務 2：把模板產生的設定推到兩台 C8Kv，再自動核驗 BGP
#
# 流程：
#   1. 從資料庫讀規劃 → 用同一套模板產生設定（跟任務 1 一樣）
#   2. ThreadPoolExecutor 同時連兩台：send_config_set 下發 + save_config（write mem）
#   3. 核驗（BGP 收斂要時間 → 最多重試 6 輪，每輪隔 10 秒）：
#        - BGP 鄰居 up、Remote AS 對、PfxRcd = 1
#        - 對方 Loopback100 /32 在路由表，Known via bgp，下一跳 = 對方 Gi3
#        - ping 對方 Loopback100 source Loopback100 repeat 5 → 5/5
#   4. 印表格，把每輪的原始輸出存到 work/C8Kv1-verify.txt
# ============================================================

import time
from netmiko import ConnectHandler
from pathlib import Path
from jinja2 import Template
from bgp_models import Router,session_factory
from concurrent.futures import ThreadPoolExecutor   # 多執行緒：兩台同時做，不用一台等一台

template_dir = Path(__file__).parent / 'templates'

interface_template = Template((template_dir / 'interfaces.j2').read_text() , trim_blocks=True,lstrip_blocks=True)
bgp_template = Template((template_dir / 'bgp.j2').read_text(),trim_blocks=True,lstrip_blocks=True)

Session = session_factory()

devices = []                                        # 每台一個 dict，後面下發、核驗都用它

# ---- 1. 從資料庫讀出來，整理成 dict ----
# 為什麼要先整理成 dict？session 關掉後就不能再點 router.bgp（lazy load 會失敗），
# 所以在 with 裡面把需要的值全部拿出來
with Session() as session:
    routers = session.query(Router).order_by(Router.name).all()
    for router in routers:
        devices.append({
            'name': router.name,
            'host': router.host,                    # 管理地址：10.1.1.1 / 10.1.1.2
            # 兩個模板串起來，再 splitlines() 切成 list → send_config_set 要一行一個指令
            'config': (interface_template.render(interfaces=router.interfaces)+ bgp_template.render(bgp=router.bgp)).splitlines(),
            'peer_ip': router.bgp.neighbors[0].peer_ip,      # 鄰居 Gi3：172.16.2.2
            'remote_as': router.bgp.neighbors[0].remote_as,  # 鄰居 AS：65002
            'local_as': router.bgp.local_as,                 # 自己 AS：65001
            'lo': router.bgp.networks[0].prefix,             # 自己宣告的 Loopback100：10.101.1.1
        })

# 對方的 Loopback：找「對方的 local_as == 我的 remote_as」那台，拿它的 lo
# 例：C8Kv1 remote_as=65002 → C8Kv2 local_as=65002 → peer_lo = 10.102.2.2
for d in devices:
    for other in devices:
        if other['local_as'] == d['remote_as']:
            d['peer_lo'] = other['lo']

# ---- 2. 下發設定 ----
def apply_config(device):
    try:
        with ConnectHandler(device_type='cisco_ios',
                            host=device['host'],
                            username='admin',
                            password='Cisc0123') as conn:
            # error_pattern：設備回 % Invalid / % Incomplete / % Ambiguous 就丟錯，不會默默跳過
            conn.send_config_set(device['config'], error_pattern=r'% Invalid|% Incomplete|% Ambiguous')
            conn.save_config()                       # = write memory
        return device['name'], '配置已下发并保存'
    except Exception as e:
        # 錯誤訊息可能很多行，只取第一行放進表格
        return device['name'], f'下发失败: {str(e).splitlines()[0]}'

print('=' * 20, '配置下发', '=' * 20)
print(f"{'Device':<10}{'Status'}")
with ThreadPoolExecutor(max_workers=2) as pool:
    # pool.map(函式, list) → 每台丟給一個執行緒；回傳順序跟 devices 一樣
    results = pool.map(apply_config, devices)
    for name, status in results:
        print(f'{name:<10}{status}')
print()

# ---- 3. 核驗：跑 4 個 show 指令，原文存在 dict ----
def verify(device):
    peer_lo = device['peer_lo']
    cmds = [
        'show ip bgp summary',
        f'show ip bgp {peer_lo}',
        f'show ip route {peer_lo}',
        f'ping {peer_lo} source Loopback100 repeat 5',
    ]
    outputs = {}                                     # key = 指令，value = 原始輸出
    with ConnectHandler(device_type='cisco_ios',
                        host=device['host'],
                        username='admin',
                        password='Cisc0123') as conn:
        for cmd in cmds:
            outputs[cmd] = conn.send_command(cmd, read_timeout=30)   # ping 比較久 → 30 秒
    return outputs

# show ip bgp summary 的鄰居那行：
#   172.16.2.2      4        65002       5       5        2    0    0 00:01:01        1
#   parts[0]=peer  parts[1]=V  parts[2]=AS  ...  parts[-1]=PfxRcd（還沒起來會是 Idle / Active）
def check_bgp(device, output):
    for line in output.splitlines():
        if line.startswith(device['peer_ip']):
            parts = line.split()
            return parts[2] == str(device['remote_as']) and parts[-1] == '1'
    return False

def get_pfxrcd(device, output):                      # 給表格顯示用：拿最後一欄
    for line in output.splitlines():
        if line.startswith(device['peer_ip']):
            return line.split()[-1]
    return '-'

# show ip route 10.102.2.2 拆 3 個值給表格：
#   Routing entry for 10.102.2.2/32           → prefix = 10.102.2.2/32
#   Known via "bgp 65001", distance 20 ...    → 引號裡第一個字 bgp → BGP
#   * 172.16.2.2, from 172.16.2.2, ...        → 下一跳 172.16.2.2（去掉逗號）
def get_route(output):
    prefix, proto, nh = '-', '-', '-'
    for line in output.splitlines():
        line = line.strip()
        if line.startswith('Routing entry for'):
            prefix = line.split()[-1]
        elif line.startswith('Known via'):
            proto = line.split('"')[1].split()[0].upper()
        elif line.startswith('* '):
            nh = line.split()[1].rstrip(',')
    return prefix, proto, nh

# Success rate is 100 percent (5/5), ... → 取括號裡的 5/5
def get_ping(output):
    for line in output.splitlines():
        if line.startswith('Success rate'):
            return line.split('(')[1].split(')')[0]
    return '-'

def check_route(device, output):
    from_bgp = f'Known via "bgp {device["local_as"]}"' in output    # 路由是 BGP 學來的
    next_hop = f'* {device["peer_ip"]},' in output                  # 下一跳是對方 Gi3
    return from_bgp and next_hop

def check_ping(output):
    return '(5/5)' in output

def run_checks(device, outs):                        # 3 項檢查 → {'BGP邻居': True, ...}
    peer_lo = device['peer_lo']
    return {
        'BGP邻居': check_bgp(device, outs['show ip bgp summary']),
        'BGP路由': check_route(device, outs[f'show ip route {peer_lo}']),
        '连通性': check_ping(outs[f'ping {peer_lo} source Loopback100 repeat 5']),
    }

# 重試：BGP 剛下發要幾十秒才會 Established
# 每輪都記下來 (第幾輪, 原文, 檢查結果) → 存檔時每輪都要寫進去
def verify_with_retry(device, max_rounds=6, wait=10):
    rounds = []
    for n in range(1, max_rounds + 1):
        outs = verify(device)
        checks = run_checks(device, outs)
        rounds.append((n, outs, checks))
        if all(checks.values()):                     # 3 項都 True → 不用再等
            break
        time.sleep(wait)
    return rounds

# 存檔格式：第一行「C8Kv1 10.1.1.1」，再每輪一段「指令 + 原文」
def save_verify(device, rounds):
    work_dir = Path(__file__).parent / 'work'
    work_dir.mkdir(exist_ok=True)                    # 已經存在也不報錯
    lines = [f"{device['name']} {device['host']}", '']
    for n, outs, checks in rounds:
        lines.append(f'========== 第{n}轮核验 ==========')
        for cmd, out in outs.items():
            lines.append(cmd)
            lines.append(out)
            lines.append('')
    path = work_dir / f"{device['name']}-verify.txt"
    path.write_text('\n'.join(lines), encoding='utf-8')
    return f'work/{path.name}'

# 包一層 try：一台連不上，不會讓另一台的結果也不見
def verify_device(device):
    try:
        rounds = verify_with_retry(device)
    except Exception as e:
        return device, None, f'核验执行失败: {type(e).__name__}'
    path = save_verify(device, rounds)
    return device, rounds, path

# ---- 4. 兩台同時核驗，印表格 ----
with ThreadPoolExecutor(max_workers=2) as pool:
    for device, rounds, path in pool.map(verify_device, devices):
        if rounds is None:                           # 核驗本身就失敗（例如 SSH 連不上）
            print('=' * 20, device['name'], '业务核验', '=' * 20)
            print(f"[失败] {device['name']} {path}")
            print()
            continue
        n, outs, checks = rounds[-1]                 # 只用最後一輪的結果印表格
        pfx = get_pfxrcd(device, outs['show ip bgp summary'])
        print('=' * 20, device['name'], '业务核验', '=' * 20)
        print('BGP邻居')
        print(f"{'Peer IP':<15}{'Remote AS':<12}{'Prefixes'}")
        print(f"{device['peer_ip']:<15}{device['remote_as']:<12}{pfx}")
        print()
        prefix, proto, nh = get_route(outs[f"show ip route {device['peer_lo']}"])
        print('BGP路由')
        print(f"{'Prefix':<19}{'Protocol':<12}{'Next Hop'}")
        print(f"{prefix:<19}{proto:<12}{nh}")
        print()
        ping = get_ping(outs[f"ping {device['peer_lo']} source Loopback100 repeat 5"])
        print('连通性')
        print(f"{'Source':<15}{'Target':<15}{'Ping'}")
        print(f"{'Loopback100':<15}{device['peer_lo']:<15}{ping}")
        print()
        for item, ok in checks.items():              # 哪一項沒過，就點名哪台、哪一項
            if not ok:
                print(f"[失败] {device['name']} {item} 核验未通过 (共重试 {n} 轮)")
        print('核验原文已保存:', path)
        print()
