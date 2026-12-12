from ... import calendar
from ...common import today


def dispatch(s, r, request, response, body):
    query = request.query_params
    path = request.scope["route"].path
    if path == "/api/calendar/day":
        return calendar.day_summary(s, r, query.get("date", today()))
    if path == "/api/calendar":
        return calendar.month_summary(s, r, query.get("month", today()[:7]))
    return NotImplemented
