# SQLAlchemy 模型：保留原表名、字段名、精度、默认值、索引和外键行为。
"""SQLAlchemy mappings preserving existing MySQL names and precision."""

from uuid import uuid4

from sqlalchemy import (
    Boolean,
    Column,
    ForeignKey,
    Index,
    Integer,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import CHAR, DATETIME, DECIMAL, TEXT, VARCHAR

from .base import Base


class Schedule(Base):
    __tablename__ = "Schedule"
    id = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        primary_key=True,
        nullable=False,
        default=lambda: str(uuid4()),
        comment="唯一标识",
    )
    userId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        ForeignKey("User.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        comment="所属用户标识，用于数据隔离",
    )
    importedFromId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        nullable=True,
        comment="备份来源计划标识，用于重复导入识别",
    )
    name = Column(
        VARCHAR(100, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="计划显示名称",
    )
    operation = Column(
        VARCHAR(16, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="操作类型：expense 支出或 transfer 转账",
    )
    sourceId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="支出或转出资产账户标识",
    )
    targetId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        nullable=True,
        comment="转入账户标识；支出计划为空",
    )
    amount = Column(DECIMAL(24, 8), nullable=False, comment="原币支出或转出金额")
    received = Column(
        DECIMAL(24, 8), nullable=False, comment="原币到账金额；支出计划为零"
    )
    nextAt = Column(
        DATETIME(fsp=3), nullable=False, comment="下次到期业务时间对应的 UTC"
    )
    intervalDays = Column(
        Integer, nullable=False, comment="重复间隔天数；零表示仅执行一次"
    )
    enabled = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("1"),
        comment="是否启用计划",
    )
    completed = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("0"),
        comment="一次性计划是否已执行完毕",
    )
    notes = Column(
        TEXT(collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="用户备注，原文保留",
    )
    __table_args__ = (
        Index("Schedule_userId_enabled_nextAt_idx", "userId", "enabled", "nextAt"),
        UniqueConstraint(
            "userId", "importedFromId", name="Schedule_userId_importedFromId_key"
        ),
        {"comment": "按需执行的定时支出或转账计划"},
    )
