from ... import admin_icons


def dispatch(s, r, request, response, body):
    if request.method == "GET":
        return admin_icons.list_shared(s, r, request.query_params)
    return admin_icons.set_removed(
        s, r, request.path_params["id"], body, removed=request.method == "DELETE"
    )
