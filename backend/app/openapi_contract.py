"""Compatibility export for the bundled HTTP specification."""

from .contracts import load_contract

DOCUMENT = load_contract("openapi")
