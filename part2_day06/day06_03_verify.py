import os
import time

from nornir.core.task import Result, Task
from nornir_netmiko.tasks import netmiko_send_command

from day06_01_preview import WORK_DIR, init_routers

MAX_ROUNDS = 6
WAIT_SECONDS = 10


def get_plan(task: Task) -> dict:
    neighbor = task.host['neighbors'][0]
    peer_lo = '-'
    for other in task.nornir.inventory.hosts.values():
        if other['local_as'] == neighbor['remote_as']:
            peer_lo = other['networks'][0]['prefix']
    return {
        'peer_ip': neighbor['peer_ip'],
        'remote_as': neighbor['remote_as'],
        'local_as': task.host['local_as'],
        'peer_lo': peer_lo,
    }


def check_bgp(plan: dict, output: str) -> bool:
    for line in output.splitlines():
        if line.startswith(plan['peer_ip']):
            parts = line.split()
            return parts[2] == str(plan['remote_as']) and parts[-1] == '1'
    return False


def check_route(plan: dict, output: str) -> bool:
    from_bgp = f'Known via "bgp {plan["local_as"]}"' in output
    next_hop = f'* {plan["peer_ip"]},' in output
    return from_bgp and next_hop


def check_ping(output: str) -> bool:
    return '(5/5)' in output


def get_pfxrcd(plan: dict, output: str) -> str:
    for line in output.splitlines():
        if line.startswith(plan['peer_ip']):
            return line.split()[-1]
    return '-'


def get_route(output: str) -> tuple:
    prefix, proto, next_hop = '-', '-', '-'
    for line in output.splitlines():
        line = line.strip()
        if line.startswith('Routing entry for'):
            prefix = line.split()[-1]
        elif line.startswith('Known via'):
            proto = line.split('"')[1].split()[0].upper()
        elif line.startswith('* '):
            next_hop = line.split()[1].rstrip(',')
    return prefix, proto, next_hop


def get_ping(output: str) -> str:
    for line in output.splitlines():
        if line.startswith('Success rate'):
            return line.split('(')[1].split(')')[0]
    return '-'


def verify(task: Task) -> Result:
    plan = get_plan(task)
    peer_lo = plan['peer_lo']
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
            outputs[cmd] = task.run(task=netmiko_send_command, command_string=cmd, read_timeout=30)[0].result
        checks = {
            'BGP邻居': check_bgp(plan, outputs[cmds[0]]),
            'BGP路由': check_route(plan, outputs[cmds[2]]),
            '连通性': check_ping(outputs[cmds[3]]),
        }
        rounds.append((n, outputs, checks))
        if all(checks.values()):
            break
        time.sleep(WAIT_SECONDS)
    return Result(host=task.host, result={'plan': plan, 'rounds': rounds})


def save_verify(name: str, host: str, rounds: list) -> str:
    WORK_DIR.mkdir(exist_ok=True)
    lines = [f'{name} {host}', '']
    for n, outputs, checks in rounds:
        lines.append(f'========== 第{n}轮核验 ==========')
        for cmd, out in outputs.items():
            lines.append(cmd)
            lines.append(out)
            lines.append('')
    path = WORK_DIR / f'{name}-verify.txt'
    path.write_text('\n'.join(lines), encoding='utf-8')
    return f'work/{path.name}'


def print_report(name: str, plan: dict, rounds: list, path: str) -> None:
    n, outputs, checks = rounds[-1]
    peer_lo = plan['peer_lo']
    pfx = get_pfxrcd(plan, outputs['show ip bgp summary'])
    prefix, proto, next_hop = get_route(outputs[f'show ip route {peer_lo}'])
    ping = get_ping(outputs[f'ping {peer_lo} source Loopback100 repeat 5'])
    print('=' * 20, name, '业务核验', '=' * 20)
    print('BGP邻居')
    print(f"{'Peer IP':<15}{'Remote AS':<12}{'Prefixes'}")
    print(f"{plan['peer_ip']:<15}{plan['remote_as']:<12}{pfx}")
    print()
    print('BGP路由')
    print(f"{'Prefix':<19}{'Protocol':<12}{'Next Hop'}")
    print(f'{prefix:<19}{proto:<12}{next_hop}')
    print()
    print('连通性')
    print(f"{'Source':<15}{'Target':<15}{'Ping'}")
    print(f"{'Loopback100':<15}{peer_lo:<15}{ping}")
    print()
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

    for name in sorted(result):
        multi_result = result[name]
        if multi_result.failed:
            print('=' * 20, name, '业务核验', '=' * 20)
            print(f'[失败] {name} 核验执行失败: {type(multi_result[-1].exception).__name__}')
            print()
            continue
        data = multi_result[0].result
        host = routers.inventory.hosts[name].hostname
        path = save_verify(name, host, data['rounds'])
        print_report(name, data['plan'], data['rounds'], path)


if __name__ == '__main__':
    main()