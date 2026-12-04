# ============================================================
# 第二部分 Day03 任務 1：從資料庫讀 BGP 規劃，用 Jinja2 模板產生設定
#
# 流程：
#   1. 讀 templates/ 底下兩個模板（interfaces.j2、bgp.j2）
#   2. 從 PostgreSQL 查出所有 Router（依名稱排序）
#   3. 每台：印「C8Kv1 AS65001 配置已生成」→ 介面設定 → BGP 設定
#   4. 只讀資料庫，不讀 JSON（資料在 day02 已經入庫）
# ============================================================

from pathlib import Path
from jinja2 import Template                        # Template(文字) → 之後 .render(變數=值) 產生結果
from bgp_models import Router,session_factory      # 跟 day02 同一份 ORM 模型

# Path(__file__).parent = 這支 .py 所在的資料夾；/ 'templates' = 底下的 templates 資料夾
template_dir = Path(__file__).parent / 'templates'

# read_text() 把模板讀成字串，交給 Template
# trim_blocks=True   → {% ... %} 那行後面的換行吃掉（不會多出空行）
# lstrip_blocks=True → {% ... %} 前面的空白吃掉（縮排不會亂）
# 注意：%} 後面如果多一個空格，trim_blocks 就失效，會多一行空行
interface_template = Template((template_dir / 'interfaces.j2').read_text() , trim_blocks=True,lstrip_blocks=True)
bgp_template = Template((template_dir / 'bgp.j2').read_text(),trim_blocks=True,lstrip_blocks=True)

Session = session_factory()                        # 拿到 sessionmaker（工廠）

with Session() as session:                         # Session() 要加括號 → 才是真正開一個連線
    routers = session.query(Router).order_by(Router.name).all()
    for router in routers:
        # router.bgp 是一對一（uselist=False）→ 直接 .local_as
        print(f"{router.name} AS{router.bgp.local_as} 配置已生成")
        # 模板裡用的變數名稱 = render() 的參數名稱：interfaces=、bgp=
        print(interface_template.render(interfaces=router.interfaces))
        print(bgp_template.render(bgp=router.bgp))
        print()                                    # 兩台之間空一行
