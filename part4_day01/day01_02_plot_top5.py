"""PART4 第1天任务2:从最新同一批次取 CPU / 内存前五，终端打印榜单并生成 4 张图表。"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from day01_models import ProcessBatch, engine

plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC", "WenQuanYi Zen Hei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

OUTPUT_DIR = Path(__file__).resolve().parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)
TOP_N = 5


def load_latest_batch():
    with Session(engine) as session:
        stmt = (
            select(ProcessBatch)
            .options(selectinload(ProcessBatch.metrics))
            .order_by(ProcessBatch.collected_at.desc(), ProcessBatch.id.desc())
            .limit(1)
        )
        batch = session.scalars(stmt).first()
        if batch is None:
            raise SystemExit("数据库中还没有任何批次，请先运行任务1的采集")
        metrics = list(batch.metrics)

    cpu_top = sorted(metrics, key=lambda m: (-m.cpu_5sec_pct, m.pid))[:TOP_N]
    mem_top = sorted(metrics, key=lambda m: (-m.memory_bytes, m.pid))[:TOP_N]
    return batch, cpu_top, mem_top


def print_ranking(batch, cpu_top, mem_top):
    print(
        f"=== {batch.device_name} ({batch.device_ip}) · 批次 #{batch.id} · "
        f"{batch.collected_at:%Y-%m-%d %H:%M:%S} ==="
    )
    print("CPU 前五（5 秒利用率 %）")
    print(f"{'Rank':<6}{'PID':<10}{'Process':<24}{'CPU(%)':<10}")
    for rank, m in enumerate(cpu_top, start=1):
        print(f"{rank:<6}{m.pid:<10}{m.process_name:<24}{m.cpu_5sec_pct:<10}")
    print("内存前五（平台进程 RSS MiB）")
    print(f"{'Rank':<6}{'PID':<10}{'Process':<24}{'Memory(MiB)':<12}")
    for rank, m in enumerate(mem_top, start=1):
        print(f"{rank:<6}{m.pid:<10}{m.process_name:<24}{m.memory_mib:<12.2f}")


def make_title(batch, chart_name: str) -> str:
    return (
        f"{batch.device_name} ({batch.device_ip}) {chart_name}\n"
        f"批次 #{batch.id} · 采样时间 {batch.collected_at:%Y-%m-%d %H:%M:%S}"
    )


def plot_bar(batch, rows, values, chart_name, unit, fmt, filename):
    labels = [f"{m.process_name}\n(PID {m.pid})" for m in rows]
    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.bar(labels, values, color="#4C72B0")
    ax.bar_label(bars, labels=[f"{v:{fmt}}" for v in values], padding=3)
    ax.set_title(make_title(batch, chart_name))
    ax.set_xlabel("进程名（PID）")
    ax.set_ylabel(unit)
    ax.set_ylim(0, max(max(values), 1) * 1.15)
    fig.tight_layout()
    path = OUTPUT_DIR / filename
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_pie(batch, rows, values, chart_name, filename):
    fig, ax = plt.subplots(figsize=(9, 7))
    ax.set_title(make_title(batch, chart_name), pad=28)
    total = sum(values)
    if total == 0:
        ax.text(
            0.5, 0.5, "前五合计为 0，占比无法计算",
            ha="center", va="center", fontsize=16, transform=ax.transAxes,
        )
        ax.set_axis_off()
    else:
        pairs = [(m, v) for m, v in zip(rows, values) if v > 0]
        labels = [f"{m.process_name}\n(PID {m.pid})" for m, _ in pairs]
        sizes = [v for _, v in pairs]
        ax.pie(
            sizes, labels=labels, autopct="%1.1f%%",
            startangle=90, counterclock=False, pctdistance=0.7, labeldistance=1.1,
        )
        ax.axis("equal")
        ax.text(0.5, -0.05, f"分母 = 本组前五合计 {total:g}", ha="center", transform=ax.transAxes)
    fig.tight_layout()
    path = OUTPUT_DIR / filename
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def main():
    batch, cpu_top, mem_top = load_latest_batch()
    print_ranking(batch, cpu_top, mem_top)

    cpu_values = [m.cpu_5sec_pct for m in cpu_top]
    mem_values = [m.memory_mib for m in mem_top]
    paths = [
        plot_bar(batch, cpu_top, cpu_values, "进程 CPU 前五", "5 秒 CPU 利用率（%）", "d", "A_cpu_top5_bar.png"),
        plot_pie(batch, cpu_top, cpu_values, "进程 CPU 前五占比", "B_cpu_top5_pie.png"),
        plot_bar(batch, mem_top, mem_values, "进程内存前五", "平台进程内存（MiB）", ".2f", "C_mem_top5_bar.png"),
        plot_pie(batch, mem_top, mem_values, "进程内存前五占比", "D_mem_top5_pie.png"),
    ]
    print("已生成图表：")
    for p in paths:
        print(f"  {p}")


if __name__ == "__main__":
    main()
