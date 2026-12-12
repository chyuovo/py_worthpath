from fastapi.responses import Response

from ... import icons


def dispatch(s, r, request, response, body):
    path = request.scope["route"].path
    if path == "/api/icons":
        return icons.list_icons(s, r, request.query_params)
    if path == "/api/icons/{id}/image":
        return Response(
            icons.image(s, r, request.path_params["id"]),
            media_type="image/png",
            headers={"X-Content-Type-Options": "nosniff"},
        )
    if path == "/api/icons/upload":
        return icons.upload(s, r, body)
    return NotImplemented
