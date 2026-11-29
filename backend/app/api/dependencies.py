"""Shared helpers that routes can ask FastAPI to provide."""

import io

import pandas as pd
from fastapi import HTTPException, Request, UploadFile

from app.core.config import settings
from app.services.model_service import ModelService


# Gives a route the loaded model service. If the model failed to load at startup,
# the route returns 503 (service unavailable) instead of crashing.
def get_service(request: Request) -> ModelService:
    service = getattr(request.app.state, "service", None)
    if service is None:
        raise HTTPException(status_code=503, detail="Model is not loaded")
    return service


# Reads an uploaded CSV safely:
# - only .csv files, at most MAX_UPLOAD_MB, UTF-8 text, at most MAX_BULK_ROWS rows
# - the file is read into memory only; nothing is written to disk.
async def read_csv_upload(file: UploadFile) -> pd.DataFrame:
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=415, detail="Please upload a .csv file")
    limit = int(settings.max_upload_mb * 1024 * 1024)
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(status_code=413, detail=f"File is larger than {settings.max_upload_mb} MB")
    if not content.strip():
        raise HTTPException(status_code=422, detail="The file is empty")
    try:
        frame = pd.read_csv(io.BytesIO(content), encoding="utf-8")
    except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as error:
        raise HTTPException(status_code=422, detail=f"Could not read the CSV file: {error}") from error
    if len(frame) == 0:
        raise HTTPException(status_code=422, detail="The CSV file has no data rows")
    if len(frame) > settings.max_bulk_rows:
        raise HTTPException(status_code=413, detail=f"Too many rows ({len(frame)}); the limit is {settings.max_bulk_rows}")
    return frame
