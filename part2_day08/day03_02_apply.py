"""沿用第3天：Netmiko 并发下发两台并保存（整理成可导入的函数，下发回显写入 work/<设备>-apply.txt）。"""
from concurrent.futures import ThreadPoolExecutor

from netmiko import ConnectHandler

from bgp_verify import USERNAME, PASSWORD, WORK_DIR


def apply_one(plan, config):
    """下发一台设备并保存；返回 (设备名, 是否成功, 状态文字)。"""
    try:
        with ConnectHandler(device_type='cisco_ios', host=plan['host'],
                            username=USERNAME, password=PASSWORD) as conn:
            output = conn.send_config_set(config.splitlines(),
                                          error_pattern=r'% Invalid|% Incomplete|% Ambiguous')
            output += '\n' + conn.save_config()
        (WORK_DIR / f"{plan['name']}-apply.txt").write_text(output, encoding='utf-8')
        return plan['name'], True, '配置已下发并保存'
    except Exception as e:
        return plan['name'], False, f'下发失败: {str(e).strip().splitlines()[0]}'


def apply_all(plans, configs):
    """并发下发全部设备并打印结果表；全部成功才返回 True。"""
    WORK_DIR.mkdir(exist_ok=True)
    print('=' * 20, '配置下发', '=' * 20)
    print(f"{'Device':<10}{'Status'}")
    with ThreadPoolExecutor(max_workers=len(plans)) as pool:
        results = list(pool.map(lambda p: apply_one(p, configs[p['name']]), plans))
    for name, _, status in results:
        print(f'{name:<10}{status}')
    print()
    return all(ok for _, ok, _ in results)
