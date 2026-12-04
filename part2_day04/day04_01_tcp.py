from pathlib import Path
from netmiko import ConnectHandler
from ntc_templates.parse import parse_output

template_dir = Path(__file__).parent / 'templates'
command = 'show tcp brief all numeric'

devices = [
    {'name':'C8Kv1','host':'10.1.1.1'},
    {'name':'C8Kv2','host':'10.1.1.2'}
]

def get_tcp_rows(device):
    with ConnectHandler(device_type='cisco_ios',
                        host=device['host'],
                        username='admin',
                        password='Cisc0123') as conn:
        output = conn.send_command(command)
    rows = parse_output(platform='cisco_ios',
                        command=command,
                        data=output,
                        template_dir=str(template_dir))
    return output,rows

def split_rows(rows):
    established = []
    listening = []
    for row in rows:
        if row['state'] == 'ESTAB':
            established.append(row)
        elif row['state'] == 'LISTEN' and '.' in row['local_addr']:
            listening.append(row)
    listening.sort(key=lambda r: (int(r['local_port']),r['local_addr']))
    return established , listening

def print_established(established):
    if not established:
        print('无已建立的 TCP 连接')
        return
    print(f'已建立的 TCP 连接 ({len(established)}条)')
    print(f"{'Local Address':<40}{'Port':<7}{'Foreign Address':<40}{'Port':<7}State")
    for r in established:
        print(f"{r['local_addr']:<40}{r['local_port']:<7}{r['foreign_addr']:<40}{r['foreign_port']:<7}{r['state']}")

def print_listening(listening):
    if not listening:
        print('无 IPv4 侦听端口')
        return
    print(f'IPv4 侦听端口 ({len(listening)}条)')
    print(f"{'Local Address':<16}{'Port':<7}State")
    for r in listening:
        print(f"{r['local_addr']:<16}{r['local_port']:<7}{r['state']}")

for device in devices:
    print(f"{'=' * 20} {device['name']} {'=' * 20}")
    try:
        output, rows = get_tcp_rows(device)
    except Exception as e:
        print(f'连接或解析失败: {type(e).__name__}: {e}')
        print()
        continue
    if not rows:
        print('解析失败, 原始输出如下:')
        print(output)
        print()
        continue
    print('解析来源: 自定义模板')
    print()
    established, listening = split_rows(rows)
    print_established(established)
    print()
    print_listening(listening)
    print()