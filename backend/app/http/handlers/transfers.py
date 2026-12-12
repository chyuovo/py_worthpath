from ... import transfers


def dispatch(s, r, request, response, body):
    """Adapt existing HTTP route parameters to the domain service."""
    p = request.path_params
    q = dict(request.query_params)
    method = request.method
    path = request.scope["route"].path
    if path == "/api/transfers":
        return (
            transfers.execute(s, r, body)
            if method == "POST"
            else transfers.list_transfers(s, r, q)
        )
    if path == "/api/transfers/revision/{revisionId}":
        return transfers.by_revision(s, r, p["revisionId"])
    if path == "/api/transfers/{id}":
        return transfers.change(s, r, p["id"], body if method == "PUT" else None)
    return NotImplemented
