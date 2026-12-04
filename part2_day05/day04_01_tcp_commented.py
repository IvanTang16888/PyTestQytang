# ============================================================
# 第二部分 Day05：重用 Day04 的 TCP 解析（改成可以被 import 的版本）
#
# 跟 part2_day04/day04_01_tcp.py 的差別：
#   1. 主程式包進 if __name__ == '__main__':
#      → 被 day05_01_collect_store.py import 時不會自己跑起來
#   2. get_tcp_rows 可以傳帳密，回傳 3 個值 (原文, rows, 來源)
#   3. 解析依序試：自訂模板 → NTC 自帶模板 → 都失敗回傳 '原文'
#      （題目規定：只拿到原文要算失敗，由 collect_store 負責 raise）
# ============================================================

from pathlib import Path
from netmiko import ConnectHandler
from ntc_templates.parse import parse_output

template_dir = Path(__file__).parent / 'templates'
command = 'show tcp brief all numeric'

devices = [
    {'name':'C8Kv1','host':'10.1.1.1'},
    {'name':'C8Kv2','host':'10.1.1.2'}
]

# username / password 有預設值 → 單獨跑這支不用傳；collect_store 呼叫時會傳進來
def get_tcp_rows(device, username='admin', password='Cisc0123'):
    with ConnectHandler(device_type='cisco_ios',
                        host=device['host'],
                        username=username,
                        password=password) as conn:
        output = conn.send_command(command)
    # 第 1 順位：自己的 templates/（index + tcp_brief.textfsm）
    try:
        rows = parse_output(platform='cisco_ios',
                            command=command,
                            data=output,
                            template_dir=str(template_dir))
        if rows:                                    # 有解析到東西才算成功
            return output, rows, '自定义模板'
    except Exception:
        pass                                        # 失敗就往下試，不要讓程式停掉
    # 第 2 順位：不給 template_dir → 用 ntc-templates 套件內建的模板
    # （目前 ntc 沒有這個指令的模板，所以實際上會走到最後）
    try:
        rows = parse_output(platform='cisco_ios',
                            command=command,
                            data=output)
        if rows:
            return output, rows, 'NTC自带模板'
    except Exception:
        pass
    # 都失敗：回傳空 list + '原文'，讓呼叫的人決定要不要報錯
    return output, [], '原文'

def split_rows(rows):
    established = []
    listening = []
    for row in rows:
        if row['state'] == 'ESTAB':
            established.append(row)
        elif row['state'] == 'LISTEN' and '.' in row['local_addr']:   # 有 '.' = IPv4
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

# 直接 python day04_01_tcp.py → __name__ 是 '__main__' → 跑下面
# 被別人 import → __name__ 是 'day04_01_tcp' → 下面不跑，只提供函式
if __name__ == '__main__':
    for device in devices:
        print(f"{'=' * 20} {device['name']} {'=' * 20}")
        try:
            output, rows, source = get_tcp_rows(device)   # 3 個值要用 3 個變數接
        except Exception as e:
            print(f'连接或解析失败: {type(e).__name__}: {e}')
            print()
            continue
        if not rows:
            print('解析失败, 原始输出如下:')
            print(output)
            print()
            continue
        print(f'解析来源: {source}')
        print()
        established, listening = split_rows(rows)
        print_established(established)
        print()
        print_listening(listening)
        print()
