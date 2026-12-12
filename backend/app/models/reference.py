# SQLAlchemy 模型：保留原表名、字段名、精度、默认值、索引和外键行为。
"""SQLAlchemy mappings preserving existing MySQL names and precision."""

from uuid import uuid4

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    ForeignKey,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import CHAR, DATETIME, DECIMAL, MEDIUMBLOB, VARCHAR

from .base import Base, utcnow


class ExchangeRate(Base):
    __tablename__ = "ExchangeRate"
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
    currency = Column(
        CHAR(3, collation="utf8mb4_unicode_ci"), nullable=False, comment="原始币种代码"
    )
    baseCurrency = Column(
        CHAR(3, collation="utf8mb4_unicode_ci"), nullable=False, comment="本位币代码"
    )
    date = Column(Date, nullable=False, comment="汇率业务日期")
    rate = Column(DECIMAL(24, 12), nullable=False, comment="每单位原币对应的本位币金额")
    source = Column(
        VARCHAR(30, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="汇率来源标识，保留已有历史来源",
    )
    __table_args__ = (
        UniqueConstraint(
            "userId",
            "currency",
            "baseCurrency",
            "date",
            name="ExchangeRate_userId_currency_baseCurrency_date_key",
        ),
        {"comment": "用户原币兑本位币的历史汇率"},
    )


class Icon(Base):
    __tablename__ = "Icon"
    id = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        primary_key=True,
        nullable=False,
        default=lambda: str(uuid4()),
        comment="唯一标识",
    )
    ownerId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        ForeignKey("User.id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True,
        comment="上传用户标识；空可表示系统图标或原用户已删除",
    )
    name = Column(
        VARCHAR(100, collation="utf8mb4_unicode_ci"), nullable=False, comment="显示名称"
    )
    shared = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("0"),
        comment="是否公开共享给已登录用户",
    )
    # 共享图标软删除仅下架，保留图片和既有账户引用。
    deletedAt = Column(DATETIME(fsp=3), nullable=True, comment="共享图标下架时间，UTC")
    hash = Column(
        CHAR(64, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="规范化图标内容的 SHA-256 摘要",
    )
    data = Column(MEDIUMBLOB, nullable=False, comment="规范化静态 PNG 图片二进制")
    createdAt = Column(
        DATETIME(fsp=3),
        nullable=False,
        default=utcnow,
        server_default=text("CURRENT_TIMESTAMP(3)"),
        comment="记录创建时间，UTC",
    )
    __table_args__ = (
        UniqueConstraint(
            "ownerId", "hash", "shared", name="Icon_ownerId_hash_shared_key"
        ),
        Index("Icon_shared_name_idx", "shared", "name"),
        Index("Icon_shared_deletedAt_name_idx", "shared", "deletedAt", "name"),
        {"comment": "可复用账户图标"},
    )


class MetalPrice(Base):
    __tablename__ = "MetalPrice"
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
    metalType = Column(
        VARCHAR(12, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="品种：gold 黄金或 silver 白银",
    )
    currency = Column(
        CHAR(3, collation="utf8mb4_unicode_ci"), nullable=False, comment="价格币种"
    )
    price = Column(DECIMAL(24, 12), nullable=False, comment="纯金属每克价格")
    date = Column(Date, nullable=False, comment="报价日期，UTC+8 自然日")
    source = Column(
        VARCHAR(20, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="价格来源：manual 或 goldapi",
    )
    quotedAt = Column(DATETIME(fsp=3), nullable=False, comment="报价对应时间，UTC")
    __table_args__ = (
        UniqueConstraint(
            "userId",
            "metalType",
            "currency",
            "date",
            name="MetalPrice_userId_metalType_currency_date_key",
        ),
        {"comment": "用户的贵金属每克参考价历史"},
    )
