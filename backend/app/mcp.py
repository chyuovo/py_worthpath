"""The MCP tool catalogue and shared operations, independent of the HTTP transport."""

from . import agent_files, agent_tools
from . import agent_operations as operations
from .common import fail, now

LATEST_PROTOCOL_VERSION = "2025-11-25"
SUPPORTED_PROTOCOL_VERSIONS = [
    "2025-11-25",
    "2025-06-18",
    "2025-03-26",
    "2024-11-05",
    "2024-10-07",
]


def schema(properties=None, required=None):
    return {
        "type": "object",
        "properties": properties or {},
        "additionalProperties": False,
        **({"required": required} if required else {}),
    }


def catalogue():
    business = []
    for tool in agent_tools.TOOLS.values():
        business.append(
            dict(
                name=tool["name"],
                description=tool["description"],
                inputSchema=tool["inputSchema"],
                annotations=dict(
                    readOnlyHint=tool["scope"] == "read",
                    destructiveHint=tool["destructive"],
                    idempotentHint=tool["scope"] != "read",
                    openWorldHint=False,
                ),
            )
        )
    protocols = {
        "state_get": schema(),
        "operation_get": schema(
            {"operationId": {"type": "string", "format": "uuid"}}, ["operationId"]
        ),
        "file_upload_request": schema(
            {"kind": {"type": "string", "enum": ["icon"]}}, ["kind"]
        ),
        "file_status": schema(
            {"fileId": {"type": "string", "format": "uuid"}}, ["fileId"]
        ),
        "icon_image": schema({"id": {"type": "string", "format": "uuid"}}, ["id"]),
        "connection_info": schema(),
        "connection_revoke": schema(),
    }
    for tool in agent_tools.CONTRACTS["protocolTools"]:
        business.append(
            dict(
                name=tool["name"],
                description=tool["description"],
                inputSchema=protocols[tool["name"]],
                annotations=dict(
                    readOnlyHint=tool["name"]
                    not in ("file_upload_request", "connection_revoke"),
                    destructiveHint=False,
                    idempotentHint=tool["name"]
                    not in ("file_upload_request", "connection_revoke"),
                    openWorldHint=False,
                ),
            )
        )
    return business


def protocol_call(s, g, name, p):
    if name in agent_tools.TOOLS:
        return operations.call(s, g, name, p)
    expected = {
        "operation_get": {"operationId"},
        "file_upload_request": {"kind"},
        "file_status": {"fileId"},
        "icon_image": {"id"},
    }
    if not isinstance(p, dict) or set(p) != expected.get(name, set()):
        fail("工具参数无效")
    if name == "state_get":
        return {"state": operations.state(s, g.userId)}
    if name == "operation_get":
        return operations.view(operations.get(s, g.userId, p["operationId"], g.id))
    if name == "connection_info":
        return dict(
            name=g.name,
            scopes=g.scopes,
            expiresAt=g.expiresAt,
            authorizationExpiresAt=g.refreshExpiresAt if g.clientId else g.expiresAt,
            resource=g.resource,
            permission="write"
            if "write" in g.scopes
            else "draft"
            if "draft" in g.scopes
            else "read",
            readHidden="hidden_read" in g.scopes,
            writeHidden="hidden_write" in g.scopes,
        )
    if name == "connection_revoke":
        g.revokedAt = now()
        return {"revoked": True}
    if name == "file_upload_request":
        if p["kind"] != "icon":
            fail("不支持的文件类型")
        if not {"draft", "write"}.intersection(g.scopes):
            fail("上传需要 draft 或 write 权限", 403)
        return agent_files.issue(s, g, "icon")
    if name == "file_status":
        return agent_files.status(g, p["fileId"])
    if name == "icon_image":
        return agent_files.issue(s, g, "image", p["id"])
    fail("未知工具")


def requires_write(name):
    tool = agent_tools.TOOLS.get(name)
    return name == "connection_revoke" or (tool is not None and tool["scope"] != "read")
