# ============================================================
# 第二部分 Day07 任務 2 只讀核驗入口（學習版，結果與 day07_03_verify.py 相同）
#
# 1. run_playbook(True)：重新讀 Excel，playbook 只跑 ①②，4 個預覽都無差異 → 配置一致
#                        有差異 → playbook 失敗 → RuntimeError（下面不會執行）
# 2. verify_device()：Netmiko 查鄰居、對端 /32 路由、ping 5/5（bgp_verify.py）
#
# 輸出：C8Kv1     配置一致  邻居正常  对端路由正常  主机路由ping 5/5
# ============================================================

from align_runner import run_playbook
from bgp_verify import verify_device

if __name__ == "__main__":
    plans = run_playbook(verify_only=True)     # 拿回同一份 Excel 資料
    all_ok = True
    for name in plans:                         # C8Kv1、C8Kv2
        ok, text = verify_device(name, plans)
        print(f"{name:<10}{text}")
        all_ok = all_ok and ok                 # 任何一台不正常 → False
    if not all_ok:
        raise SystemExit("核验未通过")          # 以失敗結束（exit code 1）
