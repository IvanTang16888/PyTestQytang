# ============================================================
# 第二部分 Day06 任務 2-2：Nornir 並發核驗 eBGP（只讀取，不改設備）
#
# 每台送 4 個指令 → 判斷 3 項（鄰居 / 路由 / ping）→ 沒全過就等 10 秒重試，最多 6 輪
# 終端機印 3 張表；每輪原文都寫進 work/C8Kv1-verify.txt（失敗的嘗試也保留）
#
# check_* / get_* 的邏輯跟 part2_day03/day03_02_apply.py 一樣，
# 差別是資料從 Nornir 清單取（get_plan），連線和並發交給 Nornir
# ============================================================

import os
import time

from nornir.core.task import Result, Task
from nornir_netmiko.tasks import netmiko_send_command   # Nornir 版 send_command（只讀）

from day06_01_preview import WORK_DIR, init_routers     # 重用任務 1

MAX_ROUNDS = 6          # 最多 6 輪
WAIT_SECONDS = 10       # 每輪間隔 10 秒 → 最長約 1 分鐘


# 從清單整理核驗需要的值；peer_lo = 對方的 Loopback100（ping、查路由用）
def get_plan(task: Task) -> dict:
    neighbor = task.host['neighbors'][0]               # {'peer_ip': '172.16.2.2', 'remote_as': 65002}
    peer_lo = '-'
    # 用 AS 號配對找出「對方」那台：對方的 local_as == 我的 remote_as
    for other in task.nornir.inventory.hosts.values():
        if other['local_as'] == neighbor['remote_as']:
            peer_lo = other['networks'][0]['prefix']   # C8Kv1 → 10.102.2.2
    return {
        'peer_ip': neighbor['peer_ip'],
        'remote_as': neighbor['remote_as'],
        'local_as': task.host['local_as'],
        'peer_lo': peer_lo,
    }


# ---------- check_*：是否通過（True / False），決定要不要重試 ----------

# show ip bgp summary 的鄰居行：
# 172.16.2.2      4        65002      16      16        3    0    0 00:11:48        1
def check_bgp(plan: dict, output: str) -> bool:
    for line in output.splitlines():
        if line.startswith(plan['peer_ip']):
            parts = line.split()
            # parts[2] = 對方 AS；parts[-1] = PfxRcd（Idle / Active 時是文字，不會是 '1'）
            return parts[2] == str(plan['remote_as']) and parts[-1] == '1'
    return False                                       # 連鄰居行都沒有


# show ip route <peer_lo>：Known via "bgp 本機AS" 且下一跳是對方 Gi3
def check_route(plan: dict, output: str) -> bool:
    from_bgp = f'Known via "bgp {plan["local_as"]}"' in output
    next_hop = f'* {plan["peer_ip"]},' in output
    return from_bgp and next_hop


def check_ping(output: str) -> bool:
    return '(5/5)' in output


# ---------- get_*：取出表格要顯示的值，抓不到回傳 '-' ----------

def get_pfxrcd(plan: dict, output: str) -> str:
    for line in output.splitlines():
        if line.startswith(plan['peer_ip']):
            return line.split()[-1]                    # '1'
    return '-'


def get_route(output: str) -> tuple:
    prefix, proto, next_hop = '-', '-', '-'
    for line in output.splitlines():
        line = line.strip()                            # 原文行首有空白
        if line.startswith('Routing entry for'):
            prefix = line.split()[-1]                  # '10.102.2.2/32'
        elif line.startswith('Known via'):
            proto = line.split('"')[1].split()[0].upper()   # 'bgp 65001' → 'bgp' → 'BGP'
        elif line.startswith('* '):
            next_hop = line.split()[1].rstrip(',')     # '172.16.2.2,' → '172.16.2.2'
    return prefix, proto, next_hop


def get_ping(output: str) -> str:
    for line in output.splitlines():
        if line.startswith('Success rate'):
            return line.split('(')[1].split(')')[0]    # '(5/5), round-trip ...' → '5/5'
    return '-'


# ---------- Nornir 任務：兩台同時跑 ----------

def verify(task: Task) -> Result:
    plan = get_plan(task)
    peer_lo = plan['peer_lo']
    # 題目「生成的核验文件内容」要求的 4 個指令，順序一樣
    cmds = [
        'show ip bgp summary',
        f'show ip bgp {peer_lo}',
        f'show ip route {peer_lo}',
        f'ping {peer_lo} source Loopback100 repeat 5',
    ]
    rounds = []
    for n in range(1, MAX_ROUNDS + 1):
        outputs = {}
        for cmd in cmds:
            # read_timeout=30：ping 不通時要等比較久（day03 踩過 ReadTimeout）
            outputs[cmd] = task.run(task=netmiko_send_command, command_string=cmd, read_timeout=30)[0].result
        checks = {
            'BGP邻居': check_bgp(plan, outputs[cmds[0]]),
            'BGP路由': check_route(plan, outputs[cmds[2]]),
            '连通性': check_ping(outputs[cmds[3]]),
        }
        rounds.append((n, outputs, checks))            # 每一輪都留（題目：不能刪失敗的嘗試）
        if all(checks.values()):
            break                                      # 3 項都過 → 不再重試
        time.sleep(WAIT_SECONDS)
    # return 在 for 外面 → 跑完所有輪才回傳
    return Result(host=task.host, result={'plan': plan, 'rounds': rounds})


# ---------- 輸出：在 main 裡依序處理，兩台的輸出才不會交錯 ----------

# 檔案格式：開頭「設備名 管理位址」→ 每輪標題 → 指令 → 完整原文 → 空行
def save_verify(name: str, host: str, rounds: list) -> str:
    WORK_DIR.mkdir(exist_ok=True)
    lines = [f'{name} {host}', '']
    for n, outputs, checks in rounds:                  # checks 這裡沒用到，只是一起拆開
        lines.append(f'========== 第{n}轮核验 ==========')
        for cmd, out in outputs.items():
            lines.append(cmd)
            lines.append(out)
            lines.append('')
    path = WORK_DIR / f'{name}-verify.txt'
    path.write_text('\n'.join(lines), encoding='utf-8')
    return f'work/{path.name}'


# 表格只顯示最後一輪（最終結果）；過程都在檔案裡
def print_report(name: str, plan: dict, rounds: list, path: str) -> None:
    n, outputs, checks = rounds[-1]
    peer_lo = plan['peer_lo']
    pfx = get_pfxrcd(plan, outputs['show ip bgp summary'])
    prefix, proto, next_hop = get_route(outputs[f'show ip route {peer_lo}'])
    ping = get_ping(outputs[f'ping {peer_lo} source Loopback100 repeat 5'])
    print('=' * 20, name, '业务核验', '=' * 20)
    print('BGP邻居')
    print(f"{'Peer IP':<15}{'Remote AS':<12}{'Prefixes'}")
    print(f"{plan['peer_ip']:<15}{plan['remote_as']:<12}{pfx}")   # 外層雙引號、裡面單引號
    print()
    print('BGP路由')
    print(f"{'Prefix':<19}{'Protocol':<12}{'Next Hop'}")
    print(f'{prefix:<19}{proto:<12}{next_hop}')
    print()
    print('连通性')
    print(f"{'Source':<15}{'Target':<15}{'Ping'}")
    print(f"{'Loopback100':<15}{peer_lo:<15}{ping}")
    print()
    # 只印沒通過的項目 → 全過時這段不印東西
    for item, ok in checks.items():
        if not ok:
            print(f'[失败] {name} {item} 核验未通过 (共核验 {n} 轮)')
    print('核验原文已保存:', path)
    print()


def main():
    routers = init_routers()
    routers.inventory.defaults.username = os.environ['NET_DEVICE_USER']
    routers.inventory.defaults.password = os.environ['NET_DEVICE_PASSWORD']
    result = routers.run(task=verify)

    for name in sorted(result):                        # C8Kv1 先印
        multi_result = result[name]
        if multi_result.failed:
            print('=' * 20, name, '业务核验', '=' * 20)
            # 最後一個子任務就是出錯的那個，例如 NetmikoAuthenticationException
            print(f'[失败] {name} 核验执行失败: {type(multi_result[-1].exception).__name__}')
            print()
            continue
        data = multi_result[0].result                  # [0] = verify 回傳的 {'plan', 'rounds'}
        host = routers.inventory.hosts[name].hostname  # '10.1.1.1'
        path = save_verify(name, host, data['rounds'])
        print_report(name, data['plan'], data['rounds'], path)


if __name__ == '__main__':
    main()
