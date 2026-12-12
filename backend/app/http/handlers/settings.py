from ...settings import refresh, settings, update_settings


def dispatch(s, r, request, response, body):
    path = request.scope["route"].path
    if path == "/api/settings":
        return (
            settings(s, r, request.query_params.get("rates"))
            if request.method == "GET"
            else update_settings(s, r, body, response, request)
        )
    if path == "/api/rates/refresh":
        return refresh(s, r)
    return NotImplemented
