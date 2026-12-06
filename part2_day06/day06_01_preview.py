from pathlib import Path

from nornir import InitNornir
from nornir.core.filter import F
from nornir.core.task import Result, Task
from nornir_jinja2.plugins.tasks import template_file
from nornir_utils.plugins.functions import print_result

BASE_DIR = Path(__file__).parent
INVENTORY_DIR = BASE_DIR / 'inventory'
TEMPLATE_DIR = BASE_DIR / 'templates'
WORK_DIR = BASE_DIR / 'work'


def init_routers():
    nr = InitNornir(
        runner={'plugin': 'threaded', 'options': {'num_workers': 2}},
        inventory={
            'plugin': 'SimpleInventory',
            'options': {
                'host_file': str(INVENTORY_DIR / 'hosts.yaml'),
                'group_file': str(INVENTORY_DIR / 'groups.yaml'),
                'defaults_file': str(INVENTORY_DIR / 'defaults.yaml'),
            },
        },
        logging={'enabled': False},
    )
    return nr.filter(F(type='router'))


def configure(task: Task) -> Result:
    interfaces = task.run(task=template_file, template='interfaces.j2', path=str(TEMPLATE_DIR))
    bgp = task.run(task=template_file, template='bgp.j2', path=str(TEMPLATE_DIR))
    config = interfaces[0].result + bgp[0].result
    return Result(host=task.host, result=config)


def main():
    routers = init_routers()
    result = routers.run(task=configure)
    print_result(result)

    WORK_DIR.mkdir(exist_ok=True)
    for name, multi_result in result.items():
        if multi_result.failed:
            print(f'{name} 配置生成失败')
            continue
        config_file = WORK_DIR / f'{name}-config.txt'
        config_file.write_text(multi_result[0].result + '\n', encoding='utf-8')
        print(f'{name} 完整配置已保存: work/{config_file.name}')


if __name__ == '__main__':
    main()
