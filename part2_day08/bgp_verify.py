"""BGP 业务核验（只读，沿用第3天的核验逻辑）：邻居、对端/32 路由、Loopback100 源 ping；原文保存到 work/<设备>-verify.txt。"""
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from netmiko import ConnectHandler

USERNAME = 'admin'
PASSWORD = 'Cisc0123'
WORK_DIR = Path(__file__).resolve().parent / 'work'


def peer_loopback(plan, plans):
    """按邻居的 remote_as 找到对端设备，取它宣告的 Loopback100 地址。"""
    remote_as = plan['neighbors'][0]['remote_as']
    for other in plans:
        if other['local_as'] == remote_as:
            return other['networks'][0]['prefix']
    raise ValueError(f"{plan['name']} 找不到 AS{remote_as} 的对端规划")


def commands(peer_lo):
    return [
        'show ip bgp summary',
        f'show ip bgp {peer_lo}',
        f'show ip route {peer_lo}',
        f'ping {peer_lo} source Loopback100 repeat 5',
    ]


def collect(plan, peer_lo):
    """登录设备，依次执行四条核验命令，返回 {命令: 原文}。"""
    with ConnectHandler(device_type='cisco_ios', host=plan['host'],
                        username=USERNAME, password=PASSWORD) as conn:
        return {cmd: conn.send_command(cmd, read_timeout=30) for cmd in commands(peer_lo)}


def check(plan, peer_lo, outs):
    peer = plan['neighbors'][0]
    cmd_sum, _, cmd_route, cmd_ping = commands(peer_lo)
    return {
        'BGP邻居': get_pfxrcd(peer['peer_ip'], outs[cmd_sum]) == '1',
        'BGP路由': (f'Known via "bgp {plan["local_as"]}"' in outs[cmd_route]
                  and f"* {peer['peer_ip']}," in outs[cmd_route]),
        '连通性': '(5/5)' in outs[cmd_ping],
    }


def get_pfxrcd(peer_ip, output):
    for line in output.splitlines():
        if line.startswith(peer_ip):
            return line.split()[-1]
    return '-'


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


def get_ping(output):
    for line in output.splitlines():
        if line.startswith('Success rate'):
            return line.split('(')[1].split(')')[0]
    return '-'


def verify_device(plan, plans, max_rounds=6, wait=10):
    """BGP 收敛需要时间：最多核验 6 轮，每轮间隔 10 秒，全部通过即停；每轮原文都保存。"""
    peer_lo = peer_loopback(plan, plans)
    rounds = []
    for n in range(1, max_rounds + 1):
        outs = collect(plan, peer_lo)
        checks = check(plan, peer_lo, outs)
        rounds.append((n, outs, checks))
        if all(checks.values()):
            break
        time.sleep(wait)

    WORK_DIR.mkdir(exist_ok=True)
    lines = [f"{plan['name']} {plan['host']}", '']
    for n, outs, _ in rounds:
        lines.append(f'========== 第{n}轮核验 ==========')
        for cmd, out in outs.items():
            lines += [cmd, out, '']
    path = WORK_DIR / f"{plan['name']}-verify.txt"
    path.write_text('\n'.join(lines), encoding='utf-8')
    return peer_lo, rounds, f'work/{path.name}'


def print_summary(plan, peer_lo, rounds, path):
    n, outs, checks = rounds[-1]
    peer = plan['neighbors'][0]
    cmd_sum, _, cmd_route, cmd_ping = commands(peer_lo)
    print('=' * 20, plan['name'], '业务核验', '=' * 20)
    print('BGP邻居')
    print(f"{'Peer IP':<15}{'Remote AS':<12}{'Prefixes'}")
    print(f"{peer['peer_ip']:<15}{peer['remote_as']:<12}{get_pfxrcd(peer['peer_ip'], outs[cmd_sum])}")
    print()
    prefix, proto, nh = get_route(outs[cmd_route])
    print('BGP路由')
    print(f"{'Prefix':<19}{'Protocol':<12}{'Next Hop'}")
    print(f'{prefix:<19}{proto:<12}{nh}')
    print()
    print('连通性')
    print(f"{'Source':<15}{'Target':<15}{'Ping'}")
    print(f"{'Loopback100':<15}{peer_lo:<15}{get_ping(outs[cmd_ping])}")
    print()
    for item, ok in checks.items():
        if not ok:
            print(f"[失败] {plan['name']} {item} 核验未通过（共核验 {n} 轮）")
    print(f'核验原文已保存：{path}')
    print()


def verify_all(plans):
    """两台并发核验，按设备顺序打印摘要；全部通过才返回 True。"""
    def run(plan):
        try:
            return plan, verify_device(plan, plans), None
        except Exception as e:
            return plan, None, f'{type(e).__name__}: {str(e).strip().splitlines()[0]}'

    all_ok = True
    with ThreadPoolExecutor(max_workers=len(plans)) as pool:
        for plan, result, error in pool.map(run, plans):
            if error:
                print('=' * 20, plan['name'], '业务核验', '=' * 20)
                print(f"[失败] {plan['name']} 核验执行失败：{error}\n")
                all_ok = False
                continue
            print_summary(plan, *result)
            all_ok = all_ok and all(result[1][-1][2].values())
    return all_ok
