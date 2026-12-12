from ... import portfolio, queries


def dispatch(s, r, request, response, body):
    """Adapt existing HTTP route parameters to the domain service."""
    p = request.path_params
    q = dict(request.query_params)
    method = request.method
    path = request.scope["route"].path
    if path == "/api/positions":
        return (
            portfolio.create(s, r, body)
            if method == "POST"
            else portfolio.list_positions(s, r, q.get("kind"))
        )
    if path == "/api/positions/{id}":
        if method == "GET":
            return portfolio.detail(s, r, p["id"])
        if method == "PATCH":
            return portfolio.edit(s, r, p["id"], body)
        return portfolio.remove(s, r, p["id"], body)
    if path == "/api/history":
        return queries.history(s, r, q)
    if path == "/api/positions/{id}/history":
        queries.own(s, r, p["id"])
        return queries.history(s, r, {**q, "positionId": p["id"]})
    if path == "/api/overview":
        return portfolio.overview(s, r)
    if path == "/api/trend":
        return portfolio.trend_data(s, r, q)
    if path == "/api/positions/{id}/inclusion":
        return portfolio.quick_meta(s, r, p["id"], body)
    if path == "/api/positions/{id}/repayment-mark":
        return portfolio.quick_meta(s, r, p["id"], body, True)
    if path == "/api/positions/{id}/deletion":
        return portfolio.deletion(s, r, p["id"])
    if path == "/api/positions/{id}/links":
        return portfolio.links(s, r, p["id"], body)
    if path == "/api/positions/{id}/revisions":
        return portfolio.revise(s, r, p["id"], body)
    if path == "/api/positions/{id}/revisions/{revisionId}":
        if method == "PUT":
            return portfolio.revise(s, r, p["id"], body, p["revisionId"])
        return portfolio.delete_revision(s, r, p["id"], p["revisionId"])
    return NotImplemented
