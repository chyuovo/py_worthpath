from ... import metals


def dispatch(s, r, request, response, body):
    path = request.scope["route"].path
    if path == "/api/metals":
        return metals.prices(s, r)
    if path == "/api/metals/refresh":
        return metals.refresh(s, r)
    if path == "/api/metals/holdings":
        return metals.create_holding(s, r, body)
    if path == "/api/metals/{id}":
        return metals.configure_holding(s, r, request.path_params["id"], body)
    if path == "/api/metals/{id}/value":
        return metals.value(s, r, request.path_params["id"], True)
    return NotImplemented
