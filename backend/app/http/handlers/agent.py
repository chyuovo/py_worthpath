from ... import agent_management as connections
from ... import agent_operations, auth, oauth


def dispatch(s, r, request, response, body):
    path = request.scope["route"].path
    params = request.path_params
    if path == "/api/agent":
        return connections.overview(s, r)
    if path == "/api/agent/tokens":
        return connections.issue_token(s, r, body, request)
    if path == "/api/agent/connections/{id}":
        if request.method == "DELETE":
            return connections.revoke(s, r, params["id"])
        return connections.update_scopes(s, r, params["id"], body, request)
    if path == "/api/agent/authorizations/{id}":
        if request.method == "GET":
            return connections.authorization(s, r, params["id"])
        return oauth.consent(s, r, params["id"], body)
    if path == "/api/agent/drafts":
        return connections.drafts(s, r, request.query_params.get("cursor"))
    if path == "/api/agent/operations/confirm-batch":
        auth.limit(request)
        return agent_operations.confirm_batch(s, r, body)
    if path == "/api/agent/operations/{id}":
        if request.method == "GET":
            return agent_operations.preview(s, r.userId, params["id"])
        return connections.confirm(s, r, params["id"], body, request)
    return NotImplemented
