# SQLAlchemy 模型：保留原表名、字段名、精度、默认值、索引和外键行为。
"""SQLAlchemy mappings preserving existing MySQL names and precision."""

from uuid import uuid4

from sqlalchemy import (
    Boolean,
    Column,
    FetchedValue,
    ForeignKey,
    Index,
    Integer,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import CHAR, DATETIME, DECIMAL, TEXT, VARCHAR

from .base import Base, utcnow


class Position(Base):
    __tablename__ = "Position"
    id = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        primary_key=True,
        nullable=False,
        default=lambda: str(uuid4()),
        comment="唯一标识",
    )
    importedFromId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        nullable=True,
        comment="备份导入来源项目标识，用于重复导入识别",
    )
    userId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        ForeignKey("User.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        comment="所属用户标识，用于数据隔离",
    )
    kind = Column(
        VARCHAR(16, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="项目类型：account 账户、asset 独立资产、debt 债务",
    )
    side = Column(
        VARCHAR(16, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="统计方向：asset 资产或借出应收、liability 负债或借入应付",
    )
    name = Column(
        VARCHAR(100, collation="utf8mb4_unicode_ci"), nullable=False, comment="显示名称"
    )
    category = Column(
        VARCHAR(40, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="项目分类代码",
    )
    groupName = Column(
        VARCHAR(60, collation="utf8mb4_unicode_ci"),
        nullable=False,
        default="",
        server_default=text("''"),
        comment="自定义账户分组",
    )
    currency = Column(
        CHAR(3, collation="utf8mb4_unicode_ci"), nullable=False, comment="原始币种代码"
    )
    notes = Column(
        TEXT(collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="用户备注，原文保留",
    )
    archived = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("0"),
        comment="是否归档；归档项目仍计入总额",
    )
    hidden = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("0"),
        comment="是否隐藏；未解锁时不参与可见范围统计",
    )
    included = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("1"),
        comment="是否参与资产负债总额及净资产轨迹",
    )
    lastRepaymentMonth = Column(
        CHAR(7, collation="utf8mb4_unicode_ci"),
        nullable=True,
        comment="最后手动标记已完成还款的业务月份，UTC+8 YYYY-MM；空表示未标记",
    )
    lastBookedDate = Column(
        CHAR(10, collation="utf8mb4_unicode_ci"),
        nullable=True,
        comment="最后手动标记已完成记账的业务日期，UTC+8 YYYY-MM-DD；空表示未标记",
    )
    metalType = Column(
        VARCHAR(12, collation="utf8mb4_unicode_ci"),
        nullable=True,
        comment="贵金属品种：gold 黄金或 silver 白银",
    )
    metalGrams = Column(DECIMAL(24, 8), nullable=True, comment="贵金属总重量，单位克")
    metalPurity = Column(
        DECIMAL(12, 8),
        nullable=False,
        default=1,
        server_default=text("1"),
        comment="贵金属纯度比例，0 至 1",
    )
    metalCostPerGram = Column(
        DECIMAL(24, 12),
        nullable=True,
        comment="买入时每克实物成本，原币；空值表示不计算盈亏",
    )
    autoValuation = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("0"),
        comment="是否随每日价格更新自动记录估值",
    )
    createdAt = Column(
        DATETIME(fsp=3),
        nullable=False,
        default=utcnow,
        server_default=text("CURRENT_TIMESTAMP(3)"),
        comment="记录创建时间，UTC",
    )
    updatedAt = Column(
        DATETIME(fsp=3),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        comment="记录更新时间，UTC",
    )
    iconId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        ForeignKey("Icon.id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True,
        comment="关联账户图标标识",
    )
    __table_args__ = (
        Index("Position_userId_kind_idx", "userId", "kind"),
        UniqueConstraint(
            "userId", "importedFromId", name="Position_userId_importedFromId_key"
        ),
        {"comment": "持有项目：账户、独立资产和借入借出债务"},
    )


class Revision(Base):
    __tablename__ = "Revision"
    id = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        primary_key=True,
        nullable=False,
        default=lambda: str(uuid4()),
        comment="唯一标识",
    )
    sequence = Column(
        Integer,
        nullable=False,
        server_default=FetchedValue(),
        comment="数据库自增唯一顺序，同业务时间按此排序",
    )
    positionId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        ForeignKey("Position.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        comment="所属持有项目标识",
    )
    amount = Column(
        DECIMAL(24, 8),
        nullable=False,
        comment="变更后的原币绝对余额，不是收支增量，禁止对全部历史求和",
    )
    effectiveDate = Column(
        DATETIME(fsp=3),
        nullable=False,
        comment="北京时间业务时间对应的 UTC，精确到分钟",
    )
    notes = Column(
        TEXT(collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="用户备注，原文保留",
    )
    reason = Column(
        VARCHAR(20, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="变更原因：初始、余额、估值、转账或借贷配对操作",
    )
    createdAt = Column(
        DATETIME(fsp=3),
        nullable=False,
        default=utcnow,
        server_default=text("CURRENT_TIMESTAMP(3)"),
        comment="记录创建时间，UTC",
    )
    updatedAt = Column(
        DATETIME(fsp=3),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        comment="记录更新时间，UTC",
    )
    __table_args__ = (
        UniqueConstraint("sequence", name="Revision_sequence_key"),
        Index(
            "Revision_positionId_effectiveDate_sequence_idx",
            "positionId",
            "effectiveDate",
            "sequence",
        ),
        Index(
            "Revision_positionId_reason_effectiveDate_sequence_idx",
            "positionId",
            "reason",
            "effectiveDate",
            "sequence",
        ),
        {"comment": "余额历史：金额为变更后的绝对余额"},
    )


class PositionLink(Base):
    __tablename__ = "PositionLink"
    id = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        primary_key=True,
        nullable=False,
        default=lambda: str(uuid4()),
        comment="唯一标识",
    )
    sourceId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        ForeignKey("Position.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        comment="关联来源项目标识，通常为债务",
    )
    targetId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        ForeignKey("Position.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        comment="关联目标项目标识，通常为账户或资产",
    )
    __table_args__ = (
        UniqueConstraint(
            "sourceId", "targetId", name="PositionLink_sourceId_targetId_key"
        ),
        {"comment": "项目关联关系，不参与金额求和"},
    )


class Transfer(Base):
    __tablename__ = "Transfer"
    id = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        primary_key=True,
        nullable=False,
        default=lambda: str(uuid4()),
        comment="唯一标识",
    )
    importedFromId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        nullable=True,
        comment="备份导入来源项目标识，用于重复导入识别",
    )
    userId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        ForeignKey("User.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        comment="所属用户标识，用于数据隔离",
    )
    sourceId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        ForeignKey("Position.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        comment="来源资产账户标识",
    )
    targetId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        ForeignKey("Position.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        comment="目标账户或债务标识",
    )
    sourceRevisionId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="来源账户配对余额历史标识",
    )
    targetRevisionId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="目标项目配对余额历史标识",
    )
    sourceCurrency = Column(
        CHAR(3, collation="utf8mb4_unicode_ci"), nullable=False, comment="来源账户币种"
    )
    targetCurrency = Column(
        CHAR(3, collation="utf8mb4_unicode_ci"), nullable=False, comment="目标项目币种"
    )
    amount = Column(
        DECIMAL(24, 8), nullable=False, comment="本次来源账户本金金额，不是变更后余额"
    )
    received = Column(
        DECIMAL(24, 8), nullable=False, comment="本次目标到账金额或债务本金金额"
    )
    fee = Column(DECIMAL(24, 8), nullable=False, comment="来源币种手续费；负数表示优惠")
    effectiveDate = Column(
        DATETIME(fsp=3),
        nullable=False,
        comment="北京时间业务时间对应的 UTC，精确到分钟",
    )
    notes = Column(
        TEXT(collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="用户备注，原文保留",
    )
    operation = Column(
        VARCHAR(16, collation="utf8mb4_unicode_ci"),
        nullable=False,
        default="transfer",
        server_default=text("'transfer'"),
        comment="操作类型：transfer 转账、borrow 借入、lend 借出、collect 收款、repay 还款",
    )
    createdAt = Column(
        DATETIME(fsp=3),
        nullable=False,
        default=utcnow,
        server_default=text("CURRENT_TIMESTAMP(3)"),
        comment="记录创建时间，UTC",
    )
    __table_args__ = (
        UniqueConstraint("sourceRevisionId", name="Transfer_sourceRevisionId_key"),
        UniqueConstraint("targetRevisionId", name="Transfer_targetRevisionId_key"),
        UniqueConstraint(
            "userId", "importedFromId", name="Transfer_userId_importedFromId_key"
        ),
        Index("Transfer_userId_effectiveDate_id_idx", "userId", "effectiveDate", "id"),
        {"comment": "资金往来及账户与债务的双边配对记账"},
    )
