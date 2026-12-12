"""Compatibility export for the bundled MCP tool specification."""

from .contracts import load_contract

CONTRACTS = load_contract("mcp")
