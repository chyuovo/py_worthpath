"""Record a failed human submission after the account transaction has rolled back."""

from fastapi import HTTPException

from ..common import one
from ..database import transaction
from ..models import AgentCall, AgentOperation


def record_submission_failure(request, error):
    if (
        request.scope["route"].path != "/api/agent/operations/{id}"
        or request.method != "POST"
    ):
        return
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        return
    message = (
        error.detail
        if isinstance(error, HTTPException)
        else "提交失败，账目已回滚；可重试或取消"
    )
    with transaction() as session:
        operation = one(
            session,
            AgentOperation,
            id=request.path_params["id"],
            userId=user_id,
            status="pending",
        )
        if operation:
            operation.result = {"status": "submission_failed", "message": message}
            session.add(
                AgentCall(
                    userId=user_id,
                    grantId=operation.grantId,
                    tool=operation.tool,
                    status="error",
                )
            )
