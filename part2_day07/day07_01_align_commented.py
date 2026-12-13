# ============================================================
# 第二部分 Day07 任務 2 對齊入口（學習版，結果與 day07_01_align.py 相同）
#
# 重新讀 Excel → Ansible ① 身份檢查 ② check_mode 預覽 + 管理口保護 ③ overridden 對齊並存檔
# 第一次：changed 可大於 0；Excel 不變再跑：兩台 changed=0（冪等）
# ============================================================

from align_runner import run_playbook

if __name__ == "__main__":
    run_playbook(verify_only=False)            # 失敗會 RuntimeError → 下一行不會印
    print("对齐完成；再次运行无差异时，设备配置任务changed=0。")
