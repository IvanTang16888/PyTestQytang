import os
import time

from fastapi import FastAPI

# 宿主机直接运行读 /proc；容器内由 compose 设 STATS_DIR=/host-stats
STATS_DIR = os.environ.get("STATS_DIR", "/proc")


def read_cpu():
    """/proc/stat 第一行 cpu 汇总，返回 (idle, total)；total 只取前 8 列"""
    with open(f"{STATS_DIR}/stat") as f:
        fields = f.readline().split()
    ticks = [int(x) for x in fields[1:9]]
    return ticks[3], sum(ticks)


def cpu_percent():
    idle0, total0 = read_cpu()
    time.sleep(1)
    idle1, total1 = read_cpu()
    busy = 1 - (idle1 - idle0) / (total1 - total0)
    return round(busy * 100, 1)


def memory_percent():
    mem = {}
    with open(f"{STATS_DIR}/meminfo") as f:
        for line in f:
            key, value = line.split(":")
            mem[key] = int(value.split()[0])
    used = mem["MemTotal"] - mem["MemAvailable"]
    return round(used / mem["MemTotal"] * 100, 1)


def usage():
    return {"cpu_percent": cpu_percent(), "memory_percent": memory_percent()}


app = FastAPI()


@app.get("/api/system/usage")
def system_usage():
    return usage()


if __name__ == "__main__":
    print(usage())
