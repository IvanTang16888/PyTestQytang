"""从 NetBox 读取两台设备的 eBGP 规划，整理成第3天结构的 plans 列表；直接运行时打印摘要并导出 work/netbox_plan.json。"""
import json
import os
from ipaddress import ip_interface
from pathlib import Path

import pynetbox

NETBOX_URL = os.environ.get('NETBOX_API', 'http://127.0.0.1:18080')
NETBOX_TOKEN = os.environ.get('NETBOX_TOKEN', '')   # Token 不写进代码：运行前 export NETBOX_TOKEN=...

DEVICE_NAMES = ['C8Kv1', 'C8Kv2']
INTERFACE_NAMES = ['GigabitEthernet3', 'Loopback100']
BGP_KEYS = ['local_as', 'router_id', 'neighbors', 'networks']

WORK_DIR = Path(__file__).resolve().parent / 'work'


def read_interface(api, device, if_name):
    """读取一个接口及其唯一的 IPv4，返回 {name, address, mask, description}。"""
    intf = api.dcim.interfaces.get(device_id=device.id, name=if_name)
    if intf is None:
        raise ValueError(f'{device.name} 缺少接口 {if_name}')
    ipv4 = [ip for ip in api.ipam.ip_addresses.filter(interface_id=intf.id)
            if ip_interface(ip.address).version == 4]
    if len(ipv4) != 1:
        raise ValueError(f'{device.name} {if_name} 应有且只有1个IPv4，实际 {len(ipv4)} 个')
    addr = ip_interface(ipv4[0].address)
    return {
        'name': if_name,
        'address': str(addr.ip),
        'mask': str(addr.netmask),
        'description': intf.description,
    }


def read_device(api, name):
    """把一台设备的 NetBox 数据整理成一个规划字典。"""
    device = api.dcim.devices.get(name=name)
    if device is None:
        raise ValueError(f'NetBox 中找不到设备 {name}')
    if device.primary_ip4 is None:
        raise ValueError(f'{name} 没有 Primary IPv4')

    bgp = (device.config_context or {}).get('homework_bgp')
    if not isinstance(bgp, dict):
        raise ValueError(f'{name} 的 Config Context 缺少 homework_bgp')
    missing = [k for k in BGP_KEYS if not bgp.get(k)]
    if missing:
        raise ValueError(f'{name} 的 homework_bgp 缺少字段：{", ".join(missing)}')

    return {
        'name': device.name,
        'host': str(ip_interface(device.primary_ip4.address).ip),
        'interfaces': [read_interface(api, device, n) for n in INTERFACE_NAMES],
        'local_as': bgp['local_as'],
        'router_id': bgp['router_id'],
        'neighbors': bgp['neighbors'],
        'networks': bgp['networks'],
    }


def read_plans():
    """每次调用都重新查询 NetBox，返回两台设备的规划列表。"""
    api = pynetbox.api(NETBOX_URL, token=NETBOX_TOKEN)
    return [read_device(api, name) for name in DEVICE_NAMES]


if __name__ == '__main__':
    plans = read_plans()
    for p in plans:
        nb = p['neighbors'][0]
        print(f"{p['name']} host={p['host']} AS={p['local_as']} "
              f"neighbor={nb['peer_ip']} remote_as={nb['remote_as']}")
    WORK_DIR.mkdir(exist_ok=True)
    (WORK_DIR / 'netbox_plan.json').write_text(
        json.dumps(plans, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
