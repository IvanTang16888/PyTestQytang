"""第3天设备基线工具：backup 只在 bootflash 没有基线文件时备份一次；restore 恢复基线并确认 BGP 为空。"""
from concurrent.futures import ThreadPoolExecutor

from netmiko import ConnectHandler

# 'backup'：首次备份（文件已存在则跳过，不覆盖）；'restore'：恢复基线
ACTION = 'restore'

DEVICES = [
    {'name': 'C8Kv1', 'host': '10.1.1.1'},
    {'name': 'C8Kv2', 'host': '10.1.1.2'},
]
USERNAME = 'admin'
PASSWORD = 'Cisc0123'

RUNNING_FILE = 'bootflash:hw-bgp-running.cfg'
STARTUP_FILE = 'bootflash:hw-bgp-startup.cfg'


def connect(device):
    return ConnectHandler(device_type='cisco_ios', host=device['host'],
                          username=USERNAME, password=PASSWORD)


def copy_file(conn, src, dst):
    """执行 copy，自动回答 Destination filename 的确认提示。"""
    out = conn.send_command_timing(f'copy {src} {dst}', read_timeout=60)
    if 'Destination filename' in out or '?' in out:
        out += conn.send_command_timing('\n', read_timeout=60)
    if '%Error' in out or '% Error' in out:
        raise RuntimeError(out.strip().splitlines()[-1])


def file_exists(conn, path):
    name = path.split(':', 1)[1]
    return name in conn.send_command(f'dir bootflash: | include {name}')


def bgp_config(conn):
    return conn.send_command('show running-config | section router bgp').strip()


def backup(device):
    lines = []
    with connect(device) as conn:
        for src, dst in [('running-config', RUNNING_FILE), ('startup-config', STARTUP_FILE)]:
            if file_exists(conn, dst):
                lines.append(f"{device['name']} {dst} 已存在，不覆盖")
            else:
                copy_file(conn, src, dst)
                lines.append(f"{device['name']} {dst} 已备份")
        lines.append(f"{device['name']} 当前BGP：{'无' if not bgp_config(conn) else '有（请确认这不是第3天基线）'}")
    return lines


def restore(device):
    lines = []
    with connect(device) as conn:
        for path in (RUNNING_FILE, STARTUP_FILE):
            if not file_exists(conn, path):
                raise RuntimeError(f'{path} 不存在，请先用 ACTION = \'backup\' 备份')
        out = conn.send_command(f'configure replace {RUNNING_FILE} force',
                                read_timeout=180, expect_string=r'#\s*$')
        if 'Rollback Done' not in out and 'rollback done' not in out.lower():
            raise RuntimeError(f'configure replace 未完成：{out.strip().splitlines()[-1]}')
        copy_file(conn, STARTUP_FILE, 'startup-config')
        lines.append(f"{device['name']} 基线已恢复")
        bgp = bgp_config(conn)
        lines.append(f"{device['name']} BGP基线为空" if not bgp else f"{device['name']} BGP未清空：\n{bgp}")
    return lines


def run(device):
    try:
        return (backup if ACTION == 'backup' else restore)(device)
    except Exception as e:
        return [f"{device['name']} 失败：{str(e).strip().splitlines()[0]}"]


if __name__ == '__main__':
    if ACTION not in ('backup', 'restore'):
        raise SystemExit("ACTION 只能是 'backup' 或 'restore'")
    with ThreadPoolExecutor(max_workers=len(DEVICES)) as pool:
        for lines in pool.map(run, DEVICES):
            print('\n'.join(lines))
