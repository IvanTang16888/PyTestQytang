import time
from netmiko import ConnectHandler
from pathlib import Path
from jinja2 import Template
from bgp_models import Router,session_factory
from concurrent.futures import ThreadPoolExecutor

template_dir = Path(__file__).parent / 'templates'

interface_template = Template((template_dir / 'interfaces.j2').read_text() , trim_blocks=True,lstrip_blocks=True)
bgp_template = Template((template_dir / 'bgp.j2').read_text(),trim_blocks=True,lstrip_blocks=True)

Session = session_factory()

devices = []

with Session() as session:
    routers = session.query(Router).order_by(Router.name).all()
    for router in routers:
        devices.append({
            'name': router.name,
            'host': router.host,
            'config': (interface_template.render(interfaces=router.interfaces)+ bgp_template.render(bgp=router.bgp)).splitlines(),
            'peer_ip': router.bgp.neighbors[0].peer_ip,
            'remote_as': router.bgp.neighbors[0].remote_as,
            'local_as': router.bgp.local_as,
            'lo': router.bgp.networks[0].prefix,
        })

for d in devices:
    for other in devices:
        if other['local_as'] == d['remote_as']:
            d['peer_lo'] = other['lo']

def apply_config(device):
    try:
        with ConnectHandler(device_type='cisco_ios',
                            host=device['host'],
                            username='admin',
                            password='Cisc0123') as conn:
            conn.send_config_set(device['config'], error_pattern=r'% Invalid|% Incomplete|% Ambiguous')
            conn.save_config()
        return device['name'], '配置已下发并保存'
    except Exception as e:
        return device['name'], f'下发失败: {str(e).splitlines()[0]}'

print('=' * 20, '配置下发', '=' * 20)
print(f"{'Device':<10}{'Status'}")
with ThreadPoolExecutor(max_workers=2) as pool:
    results = pool.map(apply_config, devices)
    for name, status in results:
        print(f'{name:<10}{status}')
print()

def verify(device):
    peer_lo = device['peer_lo']
    cmds = [
        'show ip bgp summary',
        f'show ip bgp {peer_lo}',
        f'show ip route {peer_lo}',
        f'ping {peer_lo} source Loopback100 repeat 5',
    ]
    outputs = {}
    with ConnectHandler(device_type='cisco_ios',
                        host=device['host'],
                        username='admin',
                        password='Cisc0123') as conn:
        for cmd in cmds:
            outputs[cmd] = conn.send_command(cmd, read_timeout=30)
    return outputs

def check_bgp(device, output):
    for line in output.splitlines():
        if line.startswith(device['peer_ip']):
            parts = line.split()
            return parts[2] == str(device['remote_as']) and parts[-1] == '1'
    return False

def get_pfxrcd(device, output):
    for line in output.splitlines():
        if line.startswith(device['peer_ip']):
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

def check_route(device, output):
    from_bgp = f'Known via "bgp {device["local_as"]}"' in output
    next_hop = f'* {device["peer_ip"]},' in output
    return from_bgp and next_hop

def check_ping(output):
    return '(5/5)' in output

def run_checks(device, outs):
    peer_lo = device['peer_lo']
    return {
        'BGP邻居': check_bgp(device, outs['show ip bgp summary']),
        'BGP路由': check_route(device, outs[f'show ip route {peer_lo}']),
        '连通性': check_ping(outs[f'ping {peer_lo} source Loopback100 repeat 5']),
    }

def verify_with_retry(device, max_rounds=6, wait=10):
    rounds = []
    for n in range(1, max_rounds + 1):
        outs = verify(device)
        checks = run_checks(device, outs)
        rounds.append((n, outs, checks))
        if all(checks.values()):
            break
        time.sleep(wait)
    return rounds

def save_verify(device, rounds):
    work_dir = Path(__file__).parent / 'work'
    work_dir.mkdir(exist_ok=True)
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

def verify_device(device):
    try:
        rounds = verify_with_retry(device)
    except Exception as e:
        return device, None, f'核验执行失败: {type(e).__name__}'
    path = save_verify(device, rounds)
    return device, rounds, path

with ThreadPoolExecutor(max_workers=2) as pool:
    for device, rounds, path in pool.map(verify_device, devices):
        if rounds is None:
            print('=' * 20, device['name'], '业务核验', '=' * 20)
            print(f"[失败] {device['name']} {path}")
            print()
            continue
        n, outs, checks = rounds[-1]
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
        for item, ok in checks.items():
            if not ok:
                print(f"[失败] {device['name']} {item} 核验未通过 (共重试 {n} 轮)")
        print('核验原文已保存:', path)
        print()

