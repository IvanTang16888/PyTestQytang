# ============================================================
# 第二部分 Day06 任務 1：用 Nornir 清單 + Jinja2 產生 BGP 設定（預覽）
#
# 流程：讀 inventory/ 三份 YAML → 篩選 type=router（剛好 2 台）
#       → 每台跑 configure 任務（2 個 template_file 子任務）
#       → print_result 印出 → 完整設定存到 work/C8Kv1-config.txt
# 預覽階段完全不連設備，所以每個任務都是 changed : False
#
# init_routers() 和 configure() 會被 day06_02_push.py / day06_03_verify.py import 重用
# ============================================================

from pathlib import Path

from nornir import InitNornir
from nornir.core.filter import F                      # 篩選條件 F(type='router')
from nornir.core.task import Result, Task             # 自訂任務的參數型別與回傳值
from nornir_jinja2.plugins.tasks import template_file # 用 Jinja2 模板產生文字
from nornir_utils.plugins.functions import print_result  # 印出 configure*** / changed : False 那種格式

# 以「程式所在資料夾」為基準 → 從哪個目錄執行都找得到檔案
BASE_DIR = Path(__file__).parent
INVENTORY_DIR = BASE_DIR / 'inventory'
TEMPLATE_DIR = BASE_DIR / 'templates'
WORK_DIR = BASE_DIR / 'work'


def init_routers():
    nr = InitNornir(
        # threaded + 2 個 worker → 兩台設備「同時」處理（任務 2 推設定就是並發）
        runner={'plugin': 'threaded', 'options': {'num_workers': 2}},
        inventory={
            'plugin': 'SimpleInventory',
            'options': {
                # 主機 → 組 → 預設層：同名 data 依這個順序查找
                'host_file': str(INVENTORY_DIR / 'hosts.yaml'),
                'group_file': str(INVENTORY_DIR / 'groups.yaml'),
                'defaults_file': str(INVENTORY_DIR / 'defaults.yaml'),
            },
        },
        logging={'enabled': False},                   # 不產生 nornir.log
    )
    # hosts.yaml 的 data.type: router → 篩出 C8Kv1、C8Kv2
    return nr.filter(F(type='router'))


# 函式名就是任務名 → 輸出顯示 vvvv configure ** changed : False
def configure(task: Task) -> Result:
    # 子任務 1、2：模板裡用 host["interfaces"]、host["local_as"] 取清單資料
    # nornir_jinja2 預設 trim_blocks=True + StrictUndefined（欄位打錯會直接報錯）
    interfaces = task.run(task=template_file, template='interfaces.j2', path=str(TEMPLATE_DIR))
    bgp = task.run(task=template_file, template='bgp.j2', path=str(TEMPLATE_DIR))
    # task.run 回傳 MultiResult（列表）→ [0] 取第一個結果的文字
    config = interfaces[0].result + bgp[0].result
    return Result(host=task.host, result=config)


def main():
    routers = init_routers()
    result = routers.run(task=configure)
    print_result(result)

    WORK_DIR.mkdir(exist_ok=True)                     # 已存在也不報錯
    # result 是 {主機名: MultiResult}；MultiResult[0] = configure 本身，[1][2] = 兩個 template_file
    for name, multi_result in result.items():
        if multi_result.failed:
            print(f'{name} 配置生成失败')
            continue
        config_file = WORK_DIR / f'{name}-config.txt'
        config_file.write_text(multi_result[0].result + '\n', encoding='utf-8')
        print(f'{name} 完整配置已保存: work/{config_file.name}')


# 被 import 時不會自己跑預覽
if __name__ == '__main__':
    main()
