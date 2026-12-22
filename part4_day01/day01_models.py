"""PART4 第1天任务1：SNMPv3 进程采集的两张业务表（批次主表 + 进程明细表）。"""
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Numeric, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from settings import db_url

engine = create_engine(db_url, hide_parameters=True)


class Base(DeclarativeBase):
    pass


class ProcessBatch(Base):
    """主表：每次 SNMP 采集记一笔（批次）。"""
    __tablename__ = "aiops_process_batch"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_name: Mapped[str] = mapped_column(String(64))
    device_ip: Mapped[str] = mapped_column(String(64))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    metrics: Mapped[list["ProcessMetric"]] = relationship(
        back_populates="batch", cascade="all, delete-orphan"
    )


class ProcessMetric(Base):
    """明细表：每个进程一行，用 batch_id 连回主表。"""
    __tablename__ = "aiops_process_metric"

    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("aiops_process_batch.id"), index=True)
    pid: Mapped[int]
    process_name: Mapped[str] = mapped_column(String(128))
    cpu_5sec_pct: Mapped[int]
    memory_bytes: Mapped[int] = mapped_column(BigInteger)
    memory_mib: Mapped[float] = mapped_column(Numeric(12, 2, asdecimal=False))

    batch: Mapped[ProcessBatch] = relationship(back_populates="metrics")


if __name__ == "__main__":
    Base.metadata.create_all(engine)
    print("已建立/确认两张表：aiops_process_batch、aiops_process_metric")
