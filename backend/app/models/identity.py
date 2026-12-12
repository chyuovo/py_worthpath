# SQLAlchemy 模型：保留原表名、字段名、精度、默认值、索引和外键行为。
"""SQLAlchemy mappings preserving existing MySQL names and precision."""

from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    ForeignKey,
    Index,
    Integer,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import CHAR, DATETIME, VARCHAR

from .base import Base, utcnow


class User(Base):
    __tablename__ = "User"
    id = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        primary_key=True,
        nullable=False,
        default=lambda: str(uuid4()),
        comment="唯一标识",
    )
    username = Column(
        VARCHAR(64, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="登录用户名，唯一",
    )
    passwordHash = Column(
        VARCHAR(255, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="登录密码的 bcrypt 哈希，不存储明文",
    )
    role = Column(
        VARCHAR(16, collation="utf8mb4_unicode_ci"),
        nullable=False,
        default="user",
        server_default=text("'user'"),
        comment="系统权限：admin、user 或 readonly；管理员不能查看其他用户财务数据",
    )
    banned = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("0"),
        comment="封禁后禁止登录和使用已有会话、MCP 授权",
    )
    mustChangePassword = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("0"),
        comment="首次登录必须设置新的强密码",
    )
    baseCurrency = Column(
        CHAR(3, collation="utf8mb4_unicode_ci"),
        nullable=False,
        default="CNY",
        server_default=text("'CNY'"),
        comment="本位币代码",
    )
    hiddenMenus = Column(
        VARCHAR(128, collation="utf8mb4_unicode_ci"),
        nullable=False,
        default="",
        server_default=text("''"),
        comment="隐藏菜单标识列表",
    )
    sessionHours = Column(
        Integer,
        nullable=False,
        default=168,
        server_default=text("168"),
        comment="登录有效时长（小时），范围 1 至 720",
    )
    requireHiddenPassword = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("1"),
        comment="查看隐藏项目是否需要再次验证密码",
    )
    overviewCards = Column(
        JSON, nullable=True, comment="总览显示的卡片键列表，NULL 表示默认全部显示"
    )
    includeIndependentAssets = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("1"),
        comment="独立资产是否参与资产总览和净资产轨迹",
    )
    accountGroupOrder = Column(
        JSON, nullable=True, comment="账户分组显示顺序；空值表示沿用默认顺序"
    )
    showNotes = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("1"),
        comment="是否显示备注",
    )
    idleMinutes = Column(
        Integer,
        nullable=False,
        default=30,
        server_default=text("30"),
        comment="无操作退出分钟数，0 表示关闭",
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
        UniqueConstraint("username", name="User_username_key"),
        {"comment": "用户及个人设置"},
    )


class Session(Base):
    __tablename__ = "Session"
    id = Column(
        CHAR(64, collation="utf8mb4_unicode_ci"),
        primary_key=True,
        nullable=False,
        comment="随机会话令牌的 SHA-256 摘要",
    )
    userId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        ForeignKey("User.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        comment="所属用户标识，用于数据隔离",
    )
    expiresAt = Column(DATETIME(fsp=3), nullable=False, comment="会话过期时间，UTC")
    lastActivity = Column(
        DATETIME(fsp=3),
        nullable=False,
        default=utcnow,
        server_default=text("CURRENT_TIMESTAMP(3)"),
        comment="最后有效交互时间，UTC",
    )
    revealUntil = Column(
        DATETIME(fsp=3),
        nullable=True,
        comment="隐藏项目授权截止时间，UTC；空表示未解锁",
    )
    backupDigest = Column(
        CHAR(64, collation="utf8mb4_unicode_ci"),
        nullable=True,
        comment="已下载备份内容的 SHA-256 摘要",
    )
    backupExpiresAt = Column(
        DATETIME(fsp=3), nullable=True, comment="备份清空确认凭据截止时间，UTC"
    )
    __table_args__ = (
        Index("Session_userId_idx", "userId"),
        {"comment": "登录会话与隐藏项目查看授权"},
    )


class WechatIdentity(Base):
    __tablename__ = "WechatIdentity"
    id = Column(
        CHAR(64, collation="ascii_bin"),
        primary_key=True,
        comment="AppID 与 OpenID 组合的 SHA-256 摘要",
    )
    appId = Column(
        VARCHAR(32, collation="ascii_bin"), nullable=False, comment="微信小程序 AppID"
    )
    userId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        ForeignKey(
            "User.id",
            name="WechatIdentity_userId_fkey",
            ondelete="CASCADE",
            onupdate="CASCADE",
        ),
        nullable=False,
        comment="绑定的 WorthPath 账号",
    )
    createdAt = Column(
        DATETIME(fsp=3),
        nullable=False,
        default=utcnow,
        server_default=text("CURRENT_TIMESTAMP(3)"),
        comment="绑定时间，UTC",
    )
    __table_args__ = (
        UniqueConstraint("userId", "appId", name="WechatIdentity_userId_appId_key"),
        {"comment": "微信小程序与 WorthPath 账号的绑定"},
    )
