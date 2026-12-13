"""Day07 任务2 只读核验入口：重新读Excel → 配置一致性（①②）→ BGP业务核验。"""
from align_runner import run_playbook
from bgp_verify import verify_device

if __name__ == "__main__":
    plans = run_playbook(verify_only=True)
    all_ok = True
    for name in plans:
        ok, text = verify_device(name, plans)
        print(f"{name:<10}{text}")
        all_ok = all_ok and ok
    if not all_ok:
        raise SystemExit("核验未通过")
