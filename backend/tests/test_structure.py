"""Frozen compatibility checks for the module split; no database connection needed."""

import hashlib
import json

from jsonschema import Draft202012Validator
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateIndex, CreateTable

from app.mcp_contracts import CONTRACTS
from app.models import Base, User, utcnow
from app.openapi_contract import DOCUMENT
from app.routes import ROUTES


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()


def test_schema_matches_pre_refactor_mysql_ddl():
    # Captured from the previous model file: types, precision, comments, keys and indexes.
    ddl = []
    for table in Base.metadata.sorted_tables:
        if table.name == "WechatIdentity":
            continue
        ddl.append(str(CreateTable(table).compile(dialect=mysql.dialect())))
        ddl.extend(
            sorted(
                str(CreateIndex(index).compile(dialect=mysql.dialect()))
                for index in table.indexes
            )
        )
    assert len(Base.metadata.tables) == 16
    assert (
        digest(ddl)
        == "acfac002028d339aad2d01584e4d25460e6b2239b074413104e1f0a348e0eb17"
    )
    assert utcnow().microsecond % 1000 == 0
    assert User.metadata is Base.metadata


def test_public_contracts_match_expected_versions():
    assert (
        digest(DOCUMENT)
        == "cb58f900818327dc78fc4e2fe87becde7524dc4c2824b038b7fb0f236ca17143"
    )
    assert (
        digest(CONTRACTS)
        == "79dccf3ec5a55361d6db0f358bd94fbc5221399a9a32c03913b38ba78526408c"
    )
    assert (
        digest(ROUTES)
        == "6c3cfaa8d3afe7427f3ce89329c49e6369315fce7e7f1801723bcad4c009a921"
    )


def test_mcp_schemas_and_tool_names_are_valid():
    names = [tool["name"] for tool in CONTRACTS["tools"] + CONTRACTS["protocolTools"]]
    assert len(names) == len(set(names))
    for tool in CONTRACTS["tools"]:
        Draft202012Validator.check_schema(tool["inputSchema"])
