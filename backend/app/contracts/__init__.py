"""Versioned HTTP/MCP resources, loaded without frontend or network dependencies."""

import json
from importlib.resources import files


def load_contract(name: str) -> dict:
    """Load a bundled specification; fail on missing/invalid package data at startup."""
    return json.loads(
        files(__package__).joinpath(name + ".json").read_text(encoding="utf-8")
    )
