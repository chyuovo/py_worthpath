from fastapi.responses import Response

from ... import backup_restore as backup


def dispatch(s, r, request, response, body):
    path = request.scope["route"].path
    if path == "/api/backup":
        content, day = backup.download(s, r)
        return Response(
            content,
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="worthpath-{day}.zip"'
            },
        )
    if path == "/api/backup/clear-status":
        return backup.clear_status(s, r)
    if path == "/api/backup/clear":
        return backup.clear(s, r, body)
    if path == "/api/backup/upload":
        return backup.preview_file(s, r, body.get("_filePath"))
    if path == "/api/backup/import-file":
        return backup.import_file(s, r, body)
    return NotImplemented
