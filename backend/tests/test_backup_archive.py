"""Verify resource refactoring preserves ZIP v9 integrity and pure validation."""

import copy
import io
import zipfile

import pytest
from fastapi import HTTPException

from app.backup import fingerprint, pack, unpack, uploads, validate
from app.backup.state import uploads as registry
from app.common import DEFAULT_CARDS


@pytest.fixture
def backup():
    return dict(
        format="worthpath",
        version=9,
        exportedAt="2026-01-01T00:00:00.000Z",
        baseCurrency="CNY",
        preferences=dict(
            hiddenMenus=[],
            accountGroupOrder=[],
            sessionHours=24,
            requireHiddenPassword=True,
            overviewCards=DEFAULT_CARDS.copy(),
            includeIndependentAssets=True,
            showNotes=True,
            idleMinutes=30,
        ),
        currencies=["CNY"],
        positions=[],
        links=[],
        rates=[],
        icons=[],
        transfers=[],
        schedules=[],
        metalPrices=[],
    )


def test_zip_roundtrip_and_fingerprint(backup):
    restored = validate(unpack(pack(backup)))
    assert restored == backup
    later = copy.deepcopy(restored)
    later["exportedAt"] = "2026-02-01T00:00:00.000Z"
    assert fingerprint(restored) == fingerprint(later)
    later["preferences"]["showNotes"] = False
    assert fingerprint(later) != fingerprint(restored)
    assert uploads is registry


def test_archive_tamper_and_path_entries_are_rejected(backup):
    original = zipfile.ZipFile(io.BytesIO(pack(backup)))
    for extra in [False, True]:
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as target:
            for name in original.namelist():
                target.writestr(
                    name,
                    b"{}"
                    if name == "settings.json" and not extra
                    else original.read(name),
                )
            if extra:
                target.writestr("../outside.json", "{}")
        with pytest.raises(HTTPException):
            unpack(output.getvalue())


@pytest.mark.parametrize(
    "field,value",
    [
        ("version", 8),
        ("baseCurrency", "INVALID"),
        ("preferences", {}),
        ("positions", [{}]),
    ],
)
def test_invalid_backup_preserves_controlled_error(backup, field, value):
    backup[field] = value
    with pytest.raises(HTTPException) as error:
        validate(backup)
    assert error.value.status_code == 400


def test_metal_and_schedule_backup_roundtrip(backup):
    """Cover deferred cross-domain validators after moving the backup package."""
    from uuid import uuid4

    def position(kind):
        return dict(
            id=str(uuid4()),
            importedFromId=None,
            kind=kind,
            side="asset",
            name="Synthetic fixture",
            category="gold" if kind == "asset" else "bank",
            groupName="",
            currency="CNY",
            notes="",
            archived=False,
            hidden=False,
            included=True,
            lastRepaymentMonth=None,
            lastBookedDate=None,
            metalType="gold" if kind == "asset" else None,
            metalGrams="1.00000001" if kind == "asset" else None,
            metalPurity="1",
            metalCostPerGram=None,
            autoValuation=kind == "asset",
            createdAt="2026-01-01T00:00:00.000Z",
            updatedAt="2026-01-01T00:00:00.000Z",
            iconId=None,
            revisions=[],
        )

    account = position("account")
    metal = position("asset")
    backup["positions"] = [account, metal]
    backup["schedules"] = [
        dict(
            id=str(uuid4()),
            importedFromId=None,
            name="Fixture plan",
            operation="expense",
            sourceId=account["id"],
            targetId=None,
            amount="0.00000001",
            received="0",
            nextAt="2099-01-01T10:00",
            intervalDays=30,
            notes="",
            enabled=True,
            completed=False,
        )
    ]
    restored = validate(unpack(pack(backup)))
    assert restored == backup
