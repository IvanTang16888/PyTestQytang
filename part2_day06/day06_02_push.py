import os

from nornir.core.task import Result, Task
from nornir_netmiko.tasks import netmiko_save_config, netmiko_send_config
from nornir_utils.plugins.functions import print_result

from day06_01_preview import configure, init_routers


def deploy(task: Task) -> Result:
    config = task.run(task=configure)[0].result
    task.run(task=netmiko_send_config, config_commands=config.splitlines(),
             error_pattern=r'% Invalid|% Incomplete|% Ambiguous')
    task.run(task=netmiko_save_config)
    return Result(host=task.host, result='配置已下发并保存')


def main():
    routers = init_routers()
    routers.inventory.defaults.username = os.environ['NET_DEVICE_USER']
    routers.inventory.defaults.password = os.environ['NET_DEVICE_PASSWORD']
    result = routers.run(task=deploy)
    print_result(result)

    print('=' * 20, '配置下发', '=' * 20)
    print(f"{'Device':<10}{'Status'}")
    for name, multi_result in result.items():
        status = '下发失败' if multi_result.failed else '配置已下发并保存'
        print(f'{name:<10}{status}')


if __name__ == '__main__':
    main()