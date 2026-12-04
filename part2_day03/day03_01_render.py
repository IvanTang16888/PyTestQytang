from pathlib import Path
from jinja2 import Template
from bgp_models import Router,session_factory

template_dir = Path(__file__).parent / 'templates'

interface_template = Template((template_dir / 'interfaces.j2').read_text() , trim_blocks=True,lstrip_blocks=True)
bgp_template = Template((template_dir / 'bgp.j2').read_text(),trim_blocks=True,lstrip_blocks=True)

Session = session_factory()

with Session() as session:
    routers = session.query(Router).order_by(Router.name).all()
    for router in routers:
        print(f"{router.name} AS{router.bgp.local_as} 配置已生成")
        print(interface_template.render(interfaces=router.interfaces))
        print(bgp_template.render(bgp=router.bgp))
        print()