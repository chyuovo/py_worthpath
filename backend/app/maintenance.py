# 临时文件生命周期：仅处理本应用生成的 UUID ZIP，不触碰用户备份或其他目录。
import asyncio
import re
import time

from .config import ROOT


def prune(all_active=False):
    from .agent_files import prune_tickets
    from .backup.state import cleanup_unclaimed, prune_uploads

    prune_uploads(all_active)
    prune_tickets(all_active)
    folder = ROOT / "runtime/imports"
    if folder.exists():
        for path in folder.glob("*.zip"):
            if not re.fullmatch(r"[a-f0-9-]{36}\.zip", path.name):
                continue
            try:
                if time.time() - path.stat().st_mtime > 15 * 60:
                    cleanup_unclaimed(path)
            except FileNotFoundError:
                continue


async def run():
    while True:
        await asyncio.sleep(60)
        prune()
