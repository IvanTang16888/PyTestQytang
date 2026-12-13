# ============================================================
# 第二部分 Day07 任務 2：用 ansible-runner 的 Python 介面執行 Playbook（學習版，結果與 align_runner.py 相同）
#
# read_plan()（每次重新讀 Excel）→ inventory()（記憶體清單）→ ansible_runner.run(day07_02_align.yml)
# 對齊：run_playbook(False) → playbook 跑 ①②③
# 核驗：run_playbook(True)  → playbook 只跑 ①②
#
# ⚠️ 執行前要 activate venv：runner 背後呼叫 ansible-playbook，沒 activate 會 rc=127
# ============================================================

from pathlib import Path
from tempfile import TemporaryDirectory

import ansible_runner

from excel_plan import inventory, read_plan           # 任務 1 寫好的函式

BASE_DIR = Path(__file__).resolve().parent            # .../part2_day07
PLAYBOOK = "day07_02_align.yml"


def run_playbook(verify_only):
    plans = read_plan()                                # Excel 不合格 → 這裡就 ValueError，不連設備
    # runner 需要一個工作目錄；inventory 裡有密碼 → 用暫存目錄，跑完自動刪除
    with TemporaryDirectory() as folder:
        result = ansible_runner.run(
            private_data_dir=folder,
            project_dir=str(BASE_DIR),                 # 在作業資料夾執行 → 讀到 ansible.cfg、./collections
            inventory=inventory(plans),                # 直接傳字典，不寫 hosts.yaml
            playbook=PLAYBOOK,
            extravars={"verify_only": verify_only},    # 等於 -e verify_only=...
        )
    # rc 不是 0 或 status 不是 successful → 執行失敗（例：rc=2, status=failed）
    if result.rc != 0 or result.status != "successful":
        raise RuntimeError(f"Ansible执行未成功 (rc={result.rc}, status={result.status})")
    return plans                                       # 核驗程式接著要用同一份 Excel 資料
