"""ASGI entry point. HTTP composition is implemented in app.http."""

from .http.application import create_app

# Keep the error handler import used by existing integrations/tests compatible.
from .http.errors import routing_error

app = create_app()

__all__ = ["app", "create_app", "routing_error"]
