"""PART4 第1天任务1：SNMPv3 采集 C8Kv1 进程 CPU/内存，按 <cpu>.<pid> 对齐后作为一个批次入库。"""
import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

from pysnmp.hlapi.v3arch.asyncio import (
    ContextData,
    ObjectIdentity,
    ObjectType,
    SnmpEngine,
    UdpTransportTarget,
    UsmUserData,
    get_cmd,
    usmAesCfb128Protocol,
    usmHMACSHAAuthProtocol,
    walk_cmd,
)
from sqlalchemy.orm import Session

from day01_models import ProcessBatch, ProcessMetric, engine
from settings import auth_key, device_ip, priv_key, username

SYSNAME_OID = "1.3.6.1.2.1.1.5.0"
PROC_NAME_OID = "1.3.6.1.4.1.9.9.109.1.2.1.1.2"
CPU_5SEC_OID = "1.3.6.1.4.1.9.9.109.1.2.3.1.5"
MEM_BYTES_OID = "1.3.6.1.4.1.9.9.109.1.2.3.1.1"
TZ = ZoneInfo("Asia/Shanghai")


def _user() -> UsmUserData:
    return UsmUserData(
        username, auth_key, priv_key,
        authProtocol=usmHMACSHAAuthProtocol,
        privProtocol=usmAesCfb128Protocol,
    )


async def snmp_get(snmp_engine, target, oid: str) -> str:
    err_ind, err_stat, _, var_binds = await get_cmd(
        snmp_engine, _user(), target, ContextData(), ObjectType(ObjectIdentity(oid))
    )
    if err_ind or err_stat:
        raise RuntimeError(f"SNMP GET {oid} 失败：{err_ind or err_stat.prettyPrint()}")
    return var_binds[0][1].prettyPrint()


async def snmp_walk(snmp_engine, target, base_oid: str) -> dict[str, str]:
    result = {}
    async for err_ind, err_stat, _, var_binds in walk_cmd(
        snmp_engine, _user(), target, ContextData(), ObjectType(ObjectIdentity(base_oid)),
        lexicographicMode=False,
    ):
        if err_ind or err_stat:
            raise RuntimeError(f"SNMP WALK {base_oid} 失败：{err_ind or err_stat.prettyPrint()}")
        oid, value = var_binds[0]
        suffix = str(oid)[len(base_oid) + 1:]
        result[suffix] = value.prettyPrint()
    return result


async def collect() -> tuple[str, list[dict]]:
    snmp_engine = SnmpEngine()
    try:
        target = await UdpTransportTarget.create((device_ip, 161), timeout=2, retries=1)
        device_name = await snmp_get(snmp_engine, target, SYSNAME_OID)
        names = await snmp_walk(snmp_engine, target, PROC_NAME_OID)
        cpus = await snmp_walk(snmp_engine, target, CPU_5SEC_OID)
        mems = await snmp_walk(snmp_engine, target, MEM_BYTES_OID)
    finally:
        snmp_engine.close_dispatcher()

    rows = []
    for suffix, name in names.items():
        if suffix not in cpus or suffix not in mems:
            continue
        mem_bytes = int(mems[suffix])
        rows.append({
            "pid": int(suffix.split(".")[-1]),
            "process_name": name,
            "cpu_5sec_pct": int(cpus[suffix]),
            "memory_bytes": mem_bytes,
            "memory_mib": round(mem_bytes / 1024 / 1024, 2),
        })
    return device_name, rows


def save_batch(device_name: str, rows: list[dict]) -> ProcessBatch:
    batch = ProcessBatch(
        device_name=device_name,
        device_ip=device_ip,
        collected_at=datetime.now(TZ),
        metrics=[ProcessMetric(**row) for row in rows],
    )
    with Session(engine, expire_on_commit=False) as session:
        session.add(batch)
        session.commit()
    return batch


def run_once() -> str:
    device_name, rows = asyncio.run(collect())
    if not rows:
        raise RuntimeError("SNMP 采集到 0 条进程记录，本批次不入库")
    batch = save_batch(device_name, rows)
    summary = (
        f"写入完成：batch_id={batch.id} device={batch.device_name} "
        f"ip={batch.device_ip} time={batch.collected_at:%Y-%m-%d %H:%M:%S} "
        f"进程数={len(rows)}"
    )
    print(summary)
    return summary


if __name__ == "__main__":
    run_once()
