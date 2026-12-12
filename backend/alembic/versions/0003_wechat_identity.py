"""Store WeChat mini program account bindings."""

import sqlalchemy as sa
from sqlalchemy.dialects.mysql import CHAR, DATETIME, VARCHAR

from alembic import op

revision = "0003_wechat_identity"
down_revision = "0002_icon_soft_delete"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "WechatIdentity",
        sa.Column(
            "id",
            CHAR(64, collation="ascii_bin"),
            primary_key=True,
            comment="AppID 与 OpenID 组合的 SHA-256 摘要",
        ),
        sa.Column(
            "appId",
            VARCHAR(32, collation="ascii_bin"),
            nullable=False,
            comment="微信小程序 AppID",
        ),
        sa.Column(
            "userId",
            CHAR(36, collation="utf8mb4_unicode_ci"),
            nullable=False,
            comment="绑定的 WorthPath 账号",
        ),
        sa.Column(
            "createdAt",
            DATETIME(fsp=3),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP(3)"),
            comment="绑定时间，UTC",
        ),
        sa.ForeignKeyConstraint(
            ["userId"],
            ["User.id"],
            name="WechatIdentity_userId_fkey",
            ondelete="CASCADE",
            onupdate="CASCADE",
        ),
        sa.UniqueConstraint("userId", "appId", name="WechatIdentity_userId_appId_key"),
        comment="微信小程序与 WorthPath 账号的绑定",
    )


def downgrade():
    raise RuntimeError(
        "Dropping WeChat bindings can lock users out; restore a verified backup explicitly."
    )
