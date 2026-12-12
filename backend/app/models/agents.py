# SQLAlchemy 模型：保留原表名、字段名、精度、默认值、索引和外键行为。
"""SQLAlchemy mappings preserving existing MySQL names and precision."""

from typing import ClassVar
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Column,
    ForeignKey,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import CHAR, DATETIME, VARCHAR

from .base import Base, utcnow


class AgentCall(Base):
    __tablename__ = "AgentCall"
    id = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        primary_key=True,
        nullable=False,
        default=lambda: str(uuid4()),
        comment="审计标识",
    )
    userId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        ForeignKey("User.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        comment="所属用户标识，用于数据隔离",
    )
    grantId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="调用所属连接标识",
    )
    tool = Column(
        VARCHAR(100, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="调用的工具名称",
    )
    status = Column(
        VARCHAR(16, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="结果状态：success 或 error",
    )
    createdAt = Column(
        DATETIME(fsp=3),
        nullable=False,
        default=utcnow,
        server_default=text("CURRENT_TIMESTAMP(3)"),
        comment="调用完成时间，UTC",
    )
    __table_args__ = (
        Index("AgentCall_userId_createdAt_idx", "userId", "createdAt"),
        {"comment": "MCP 调用审计，不保存参数、密码、令牌或财务内容"},
    )


class AgentClient(Base):
    __tablename__ = "AgentClient"
    __table_args__: ClassVar[dict] = {"comment": "OAuth 动态注册客户端元数据"}
    id = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        primary_key=True,
        nullable=False,
        comment="唯一标识",
    )
    metadata_ = Column(
        "metadata", JSON, nullable=False, comment="公开客户端注册元数据，不保存用户凭据"
    )
    createdAt = Column(
        DATETIME(fsp=3),
        nullable=False,
        default=utcnow,
        server_default=text("CURRENT_TIMESTAMP(3)"),
        comment="创建时间，UTC",
    )


class AgentAuthorization(Base):
    __tablename__ = "AgentAuthorization"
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
        nullable=True,
        comment="所属用户标识，用于数据隔离",
    )
    clientId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="OAuth 客户端标识；个人令牌为空",
    )
    parameters = Column(
        JSON, nullable=False, comment="具体操作参数；禁止保存密码及令牌"
    )
    codeDigest = Column(
        CHAR(64, collation="utf8mb4_unicode_ci"),
        nullable=True,
        comment="一次性授权码 SHA-256 摘要",
    )
    expiresAt = Column(DATETIME(fsp=3), nullable=False, comment="到期时间，UTC")
    status = Column(
        VARCHAR(16, collation="utf8mb4_unicode_ci"),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
        comment="当前处理状态",
    )
    __table_args__ = (
        UniqueConstraint("codeDigest", name="AgentAuthorization_codeDigest_key"),
        {"comment": "短期 OAuth 授权请求及一次性授权码摘要"},
    )


class AgentGrant(Base):
    __tablename__ = "AgentGrant"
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
    clientId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        nullable=True,
        comment="OAuth 客户端标识；个人令牌为空",
    )
    name = Column(
        VARCHAR(100, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="用户可见连接名称",
    )
    scopes = Column(
        JSON,
        nullable=False,
        comment="权限列表：read、draft 或 write；隐藏账户附加权限 hidden_read、hidden_write",
    )
    resource = Column(
        VARCHAR(500, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="令牌适用的规范 MCP 资源地址",
    )
    accessDigest = Column(
        CHAR(64, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="访问令牌 SHA-256 摘要；完整值仅颁发时返回",
    )
    refreshDigest = Column(
        CHAR(64, collation="utf8mb4_unicode_ci"),
        nullable=True,
        comment="刷新令牌 SHA-256 摘要，使用后轮换",
    )
    expiresAt = Column(
        DATETIME(fsp=3),
        nullable=True,
        comment="访问令牌到期时间，UTC；空表示可撤销的永久个人令牌",
    )
    refreshExpiresAt = Column(
        DATETIME(fsp=3),
        nullable=True,
        comment="刷新授权到期时间，UTC；空表示永久 OAuth 授权或个人令牌不适用",
    )
    revokedAt = Column(
        DATETIME(fsp=3), nullable=True, comment="撤销时间，UTC；空表示未撤销"
    )
    sessionId = Column(
        CHAR(64, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="本连接的独立业务授权会话标识，不作为 MCP 凭证",
    )
    createdAt = Column(
        DATETIME(fsp=3),
        nullable=False,
        default=utcnow,
        server_default=text("CURRENT_TIMESTAMP(3)"),
        comment="创建时间，UTC",
    )
    __table_args__ = (
        UniqueConstraint("accessDigest", name="AgentGrant_accessDigest_key"),
        UniqueConstraint("refreshDigest", name="AgentGrant_refreshDigest_key"),
        Index("AgentGrant_userId_createdAt_idx", "userId", "createdAt"),
        {"comment": "用户授权连接、令牌摘要及资源权限"},
    )


class AgentOperation(Base):
    __tablename__ = "AgentOperation"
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
    grantId = Column(
        CHAR(36, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="发起操作的授权连接标识",
    )
    key = Column(
        VARCHAR(128, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="同用户唯一的客户端幂等键",
    )
    hash = Column(
        CHAR(64, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="工具和参数的规范摘要；拒绝同键不同参数",
    )
    tool = Column(
        VARCHAR(100, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="业务工具名称",
    )
    parameters = Column(
        JSON, nullable=False, comment="具体操作参数；禁止保存密码及令牌"
    )
    snapshot = Column(
        CHAR(64, collation="utf8mb4_unicode_ci"),
        nullable=False,
        comment="确认前的账目版本摘要，防止覆盖并发修改",
    )
    status = Column(
        VARCHAR(16, collation="utf8mb4_unicode_ci"),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
        comment="当前处理状态",
    )
    expiresAt = Column(DATETIME(fsp=3), nullable=False, comment="到期时间，UTC")
    result = Column(JSON, nullable=True, comment="结构化操作结果或最近提交失败原因")
    createdAt = Column(
        DATETIME(fsp=3),
        nullable=False,
        default=utcnow,
        server_default=text("CURRENT_TIMESTAMP(3)"),
        comment="创建时间，UTC",
    )
    completedAt = Column(DATETIME(fsp=3), nullable=True, comment="完成或取消时间，UTC")
    __table_args__ = (
        UniqueConstraint("userId", "key", name="AgentOperation_userId_key_key"),
        Index("AgentOperation_userId_createdAt_idx", "userId", "createdAt"),
        {"comment": "Agent 写入草稿、幂等记录及提交结果"},
    )
