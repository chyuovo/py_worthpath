"""ZIP v9 encoding/decoding and archive integrity limits; no database writes."""

import hashlib
import io
import json
import zipfile

from ..common import fail

FILES = [
    "settings.json",
    "currencies.json",
    "accounts.json",
    "assets.json",
    "debts.json",
    "history.json",
    "links.json",
    "rates.json",
    "icons.json",
    "transfers.json",
    "schedules.json",
]


def pack(b):
    metadata = [
        {k: v for k, v in p.items() if k != "revisions"} for p in b["positions"]
    ]
    contents = {
        "settings.json": {
            k: b[k] for k in ("baseCurrency", "preferences", "metalPrices")
        },
        "currencies.json": b["currencies"],
        "history.json": [
            {**v, "positionId": p["id"]} for p in b["positions"] for v in p["revisions"]
        ],
    }
    for name, kind in (
        ("accounts.json", "account"),
        ("assets.json", "asset"),
        ("debts.json", "debt"),
    ):
        contents[name] = [p for p in metadata if p["kind"] == kind]
    for key in ("links", "rates", "icons", "transfers", "schedules"):
        contents[key + ".json"] = b[key]
    raw = {
        name: json.dumps(contents[name], ensure_ascii=False, indent=2).encode()
        for name in FILES
    }
    raw["manifest.json"] = json.dumps(
        dict(
            format="worthpath",
            version=9,
            exportedAt=b["exportedAt"],
            files=[
                dict(name=name, sha256=hashlib.sha256(raw[name]).hexdigest())
                for name in FILES
            ],
        ),
        indent=2,
    ).encode()
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, value in raw.items():
            z.writestr(name, value)
    return output.getvalue()


def unpack(payload):
    try:
        with zipfile.ZipFile(
            io.BytesIO(payload) if isinstance(payload, bytes) else payload
        ) as z:
            entries = z.infolist()
            names = [i.filename for i in entries]
            if (
                len(names) != 12
                or set(names) != set(FILES + ["manifest.json"])
                or sum(i.file_size for i in entries) > 1024**3
                or any(i.flag_bits & 1 for i in entries)
            ):
                raise ValueError()
            raw = {n: z.read(n) for n in names}
        manifest = json.loads(raw["manifest.json"])
        if (
            set(manifest) != {"format", "version", "exportedAt", "files"}
            or manifest["format"] != "worthpath"
            or manifest["version"] != 9
        ):
            raise ValueError()
        if len(manifest["files"]) != 11 or {
            x["name"] for x in manifest["files"]
        } != set(FILES):
            raise ValueError()
        for entry in manifest["files"]:
            if hashlib.sha256(raw[entry["name"]]).hexdigest() != entry["sha256"]:
                raise ValueError()
        loaded = {n: json.loads(v.decode("utf8")) for n, v in raw.items()}
        settings = loaded["settings.json"]
        if set(settings) != {"baseCurrency", "preferences", "metalPrices"}:
            raise ValueError()
        ps = []
        for filename, kind in zip(
            ("accounts.json", "assets.json", "debts.json"), ("account", "asset", "debt")
        ):
            for p in loaded[filename]:
                if p["kind"] != kind or "revisions" in p:
                    raise ValueError()
                ps.append(p)
        grouped = {p["id"]: [] for p in ps}
        for rev in loaded["history.json"]:
            position_id = rev.pop("positionId")
            if position_id not in grouped:
                raise ValueError()
            grouped[position_id].append(rev)
        for p in ps:
            p["revisions"] = grouped[p["id"]]
        return dict(
            format="worthpath",
            version=9,
            exportedAt=manifest["exportedAt"],
            **settings,
            currencies=loaded["currencies.json"],
            positions=ps,
            **{
                k: loaded[k + ".json"]
                for k in ("links", "rates", "icons", "transfers", "schedules")
            },
        )
    except Exception:
        fail(
            "备份 ZIP 无效：仅接受当前 v9 格式，不支持旧备份。请检查 JSON 文件、完整性及文件大小（上传 512 MB，解压总计 1 GB；不限制记录条数）"
        )
