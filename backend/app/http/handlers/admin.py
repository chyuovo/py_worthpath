from ... import admin


def dispatch(s, r, request, response, body):
    if request.method == "GET":
        return admin.list_users(s, r, request.query_params)
    if request.method == "POST":
        return admin.create(s, r, body)
    user_id = request.path_params["id"]
    if request.method == "DELETE":
        return admin.remove(s, r, user_id, body, request)
    return admin.edit(s, r, user_id, body)
