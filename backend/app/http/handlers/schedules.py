from ... import schedules


def dispatch(s, r, request, response, body):
    path = request.scope["route"].path
    if path == "/api/schedules/run":
        return schedules.run(s, r)
    if path == "/api/schedules":
        if request.method == "GET":
            return schedules.list_plans(s, r)
        return schedules.create(s, r, body)
    if path == "/api/schedules/{id}":
        plan_id = request.path_params["id"]
        if request.method == "DELETE":
            return schedules.remove(s, r, plan_id)
        if request.method == "PATCH":
            return schedules.toggle(s, r, plan_id, body)
        return schedules.replace(s, r, plan_id, body)
    return NotImplemented
