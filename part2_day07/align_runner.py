"""调用 ansible-runner 的 Python 接口：读 Excel → 内存清单 → 执行 Playbook。"""
from pathlib import Path
from tempfile import TemporaryDirectory

import ansible_runner

from excel_plan import inventory, read_plan

BASE_DIR = Path(__file__).resolve().parent
PLAYBOOK = "day07_02_align.yml"


def run_playbook(verify_only):
    """每次重新读 Excel；verify_only=True 只跑①②。执行失败 → RuntimeError。"""
    plans = read_plan()
    with TemporaryDirectory() as folder:
        result = ansible_runner.run(
            private_data_dir=folder,
            project_dir=str(BASE_DIR),
            inventory=inventory(plans),
            playbook=PLAYBOOK,
            extravars={"verify_only": verify_only},
        )
    if result.rc != 0 or result.status != "successful":
        raise RuntimeError(f"Ansible执行未成功 (rc={result.rc}, status={result.status})")
    return plans
