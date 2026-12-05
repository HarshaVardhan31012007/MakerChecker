"""Bounded intake of supplemental review documents for one case submission."""

import base64
import hashlib
import json
from pathlib import PurePath
import re

from fastapi import HTTPException

MAX_BYTES = 4 * 1024 * 1024
MAX_BODY = 4 * ((MAX_BYTES + 2) // 3) + 8192
EXTENSIONS = {".pdf", ".docx", ".csv", ".tsv", ".txt", ".md", ".xlsx", ".json", ".png", ".jpg", ".jpeg"}


async def read_documents(request, *, batch=False):
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise HTTPException(415, "Send JSON with encoded documents")
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX_BODY:
            raise HTTPException(413, "Files may total up to 4 MiB")
        raw.extend(chunk)
    try:
        payload = json.loads(raw)
        submission_id = payload["submission_id"]
        files = payload["files"]
        if not isinstance(submission_id, str) or not re.fullmatch(r"[\w-]{1,128}", submission_id):
            raise ValueError
        if not isinstance(files, list) or not 1 <= len(files) <= 8:
            raise ValueError
        result, names, total = [], set(), 0
        if batch:
            roles = {item.get("purpose"): item for item in files}
            if len(files) != 2 or set(roles) != {"source_request", "actual_results"}:
                raise HTTPException(422, "Upload one source_request CSV and one actual_results CSV")
            files = [roles["source_request"], roles["actual_results"]]
        for item in files:
            name = item["name"]
            if batch and (not isinstance(name, str) or PurePath(name).suffix.lower() != ".csv"):
                raise HTTPException(422, "Both batch files must be CSVs")
            if (not isinstance(name, str) or not re.fullmatch(r"[\w ()+.,-]{1,120}", name)
                    or PurePath(name).suffix.lower() not in EXTENSIONS or (not batch and name.casefold() in names)):
                raise HTTPException(422, "Choose distinct supported filenames without paths or special characters")
            data = base64.b64decode(item["content"], validate=True)
            if not data:
                raise HTTPException(422, "Empty documents cannot be submitted")
            total += len(data)
            if total > MAX_BYTES:
                raise HTTPException(413, "Files may total up to 4 MiB")
            names.add(name.casefold())
            result.append({"name": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                           "content": base64.b64encode(data).decode("ascii")})
        return submission_id, result
    except (ValueError, KeyError, AttributeError, TypeError, RecursionError) as error:
        raise HTTPException(422, "Invalid batch submission" if batch else "Invalid submission. Select one to eight documents.") from error
