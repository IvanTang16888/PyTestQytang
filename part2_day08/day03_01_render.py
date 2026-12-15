"""沿用第3天：Jinja2 渲染接口与 BGP 配置（整理成可导入的函数，预览时写入 work/<设备>.cfg）。"""
from pathlib import Path

from jinja2 import Template

BASE_DIR = Path(__file__).resolve().parent
template_dir = BASE_DIR / 'templates'
WORK_DIR = BASE_DIR / 'work'

interface_template = Template((template_dir / 'interfaces.j2').read_text(), trim_blocks=True, lstrip_blocks=True)
bgp_template = Template((template_dir / 'bgp.j2').read_text(), trim_blocks=True, lstrip_blocks=True)


def render_config(plan):
    """把一台设备的规划渲染成配置文本（接口 + BGP）。"""
    return interface_template.render(interfaces=plan['interfaces']) + '\n' + bgp_template.render(bgp=plan) + '\n'


def preview(plans):
    """渲染全部设备：终端打印并写入 work/<设备>.cfg；返回 {设备名: 配置文本}，不连接设备。"""
    WORK_DIR.mkdir(exist_ok=True)
    configs = {}
    for plan in plans:
        config = render_config(plan)
        (WORK_DIR / f"{plan['name']}.cfg").write_text(config, encoding='utf-8')
        configs[plan['name']] = config
        print(f"{plan['name']} AS{plan['local_as']} 配置已生成")
        print(config)
    return configs
