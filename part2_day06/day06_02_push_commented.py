# ============================================================
# 第二部分 Day06 任務 2-1：Nornir 並發下發 + 存檔
#
# deploy 任務 = configure（任務 1 重用，changed : False）
#             → netmiko_send_config（changed : True）
#             → netmiko_save_config（write mem，changed : True）
# 主機那一行只要有一個子任務 changed 就是 True
#
# 帳密不寫進 YAML：從環境變數讀（~/.aiops_env 由 ~/.bashrc 自動載入）
# ============================================================

import os

from nornir.core.task import Result, Task
from nornir_netmiko.tasks import netmiko_save_config, netmiko_send_config  # Nornir 版 send_config_set / save_config
from nornir_utils.plugins.functions import print_result

from day06_01_preview import configure, init_routers   # 重用任務 1，不重寫清單和模板


def deploy(task: Task) -> Result:
    # 子任務 1：產生 19 行完整設定（字串）
    config = task.run(task=configure)[0].result
    # 子任務 2：字串切成指令列表推下去；設備回 % Invalid 等錯誤就算失敗（同 day03）
    task.run(task=netmiko_send_config, config_commands=config.splitlines(),
             error_pattern=r'% Invalid|% Incomplete|% Ambiguous')
    # 子任務 3：write mem → [OK]
    task.run(task=netmiko_save_config)
    # deploy 自己的 Result 預設 changed=False，所以輸出是 vvvv deploy ** changed : False
    return Result(host=task.host, result='配置已下发并保存')


def main():
    routers = init_routers()
    # 設在 defaults 層 → 兩台主機繼承
    routers.inventory.defaults.username = os.environ['NET_DEVICE_USER']
    routers.inventory.defaults.password = os.environ['NET_DEVICE_PASSWORD']
    result = routers.run(task=deploy)                 # num_workers=2 → 兩台同時推
    print_result(result)

    # 最後再列一張簡短摘要（同 day03 格式）
    print('=' * 20, '配置下发', '=' * 20)
    print(f"{'Device':<10}{'Status'}")
    for name, multi_result in result.items():
        # 任何子任務失敗（連線、% Invalid、存檔）→ failed 為 True
        status = '下发失败' if multi_result.failed else '配置已下发并保存'
        print(f'{name:<10}{status}')


if __name__ == '__main__':
    main()
