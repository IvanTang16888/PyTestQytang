# ============================================================
# 第二部分 Day04：用自訂 TextFSM 模板解析 show tcp brief all numeric
#
# 流程：
#   1. SSH 到 C8Kv1 / C8Kv2，各跑一次 show tcp brief all numeric
#   2. 交給 ntc-templates 的 parse_output，但指定 template_dir = 自己的 templates/
#      （templates/index 把 cisco_ios + 這個指令 對應到 tcp_brief.textfsm）
#   3. Python 只做篩選和排序，不寫 regex：
#        - ESTAB → 已建立的 TCP 连接（照原順序）
#        - LISTEN 且是 IPv4 → IPv4 侦听端口（依 port 再依地址排序）
#   4. 只印出來，不寫檔
# ============================================================

from pathlib import Path
from netmiko import ConnectHandler
from ntc_templates.parse import parse_output       # 用 ntc 的「查 index → 找模板 → 解析」流程

template_dir = Path(__file__).parent / 'templates'  # 自己的 index + tcp_brief.textfsm 放這裡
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
        output = conn.send_command(command)         # 原始文字
    # platform 要跟 index 的 Platform 欄一樣（= Netmiko 的 device_type）
    # template_dir 要給字串 → str(Path)
    # 回傳 list of dict，key 是模板 Value 名稱的小寫：local_addr、local_port ...
    rows = parse_output(platform='cisco_ios',
                        command=command,
                        data=output,
                        template_dir=str(template_dir))
    return output,rows                              # 原文也回傳 → 解析失敗時可以印出來看

# 一行原文 → 一個 dict，例：
#   7F2C1A3B4C50  10.1.1.1.22   10.1.1.254.51234  ESTAB
#   → {'local_addr': '10.1.1.1', 'local_port': '22', 'foreign_addr': '10.1.1.254',
#      'foreign_port': '51234', 'state': 'ESTAB'}
def split_rows(rows):
    established = []
    listening = []
    for row in rows:
        if row['state'] == 'ESTAB':
            established.append(row)
        # IPv4 才有「.」；IPv6 是 :: → 用有沒有 '.' 排除 IPv6
        elif row['state'] == 'LISTEN' and '.' in row['local_addr']:
            listening.append(row)
    # 先比 port（要轉 int，不然 '179' 會排在 '22' 前面），port 一樣再比地址
    listening.sort(key=lambda r: (int(r['local_port']),r['local_addr']))
    return established , listening

def print_established(established):
    if not established:                             # 空 list = False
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
    except Exception as e:                          # SSH 連不上 / 找不到模板 → 印錯誤，換下一台
        print(f'连接或解析失败: {type(e).__name__}: {e}')
        print()
        continue
    if not rows:                                    # 模板一行都沒對到 → 印原文，報解析失敗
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
