"""Day07 任务2 对齐入口：重新读Excel → Ansible比较、对齐并保存。"""
from align_runner import run_playbook

if __name__ == "__main__":
    run_playbook(verify_only=False)
    print("对齐完成；再次运行无差异时，设备配置任务changed=0。")
