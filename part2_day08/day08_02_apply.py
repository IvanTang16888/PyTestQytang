"""下发入口：每次重新查询 NetBox 取得规划，先预览两台配置；APPLY_CONFIG = True 时再下发保存并核验。"""
from day08_01_read_netbox import read_plans
from day03_01_render import preview
from day03_02_apply import apply_all
from bgp_verify import verify_all

# False：只预览（生成 work/<设备>.cfg，不连接设备）；True：预览后下发、保存并核验
APPLY_CONFIG = True


def main():
    plans = read_plans()          # 每次运行都重新查询 NetBox，不读 work/netbox_plan.json
    configs = preview(plans)
    if not APPLY_CONFIG:
        return
    if not apply_all(plans, configs):
        print('下发未全部成功：另一台可能已修改并保存，程序不会自动回退。')
        print('请先排错并恢复管理连接，再运行 lab_baseline.py 恢复两台基线，确认 BGP 为空后重新预览、下发。')
        raise SystemExit(1)
    if not verify_all(plans):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
[  ]