"""
Docstring for src.main
"""

from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from src.auth import allow_roles, generate_api_key_hash_pair, get_current_user
from src.db_operations import (
    IdNotFoundError,
    get_db_table,
    table_is_empty,
    write_to_database,
)
from src.db_session import get_db_session
from src.models.registry import UploadTables
from src.models.tables.user import APIKeyHashRead, UserRead, UserRole, User
from src.parser import parse_csv
from src.preprocessing import prepare_dataframe
from src.utils.api_utils import (
    build_upload_csv_template,
    validate_uploaded_file,
)
from src.utils.log_utils import write_logfile
from src.validation import UploadValidationError, validate_file_content

load_dotenv()


app = FastAPI(
    title="Phenobase API",
    description="API allows you to interact with the Phenobase Data Platform",
)


@app.exception_handler(UploadValidationError)
async def upload_validation_exception_handler(
    request: Request, exc: UploadValidationError
):
    """Returns all row validation errors as structured JSON."""
    return JSONResponse(
        status_code=422,
        content={
            "message": str(exc),
            "total_entries": exc.total_entries,
            "failed_entries": exc.failed_entries,
            "errors": exc.errors,
        },
    )


@app.exception_handler(IdNotFoundError)
async def id_not_found_exception_handler(request: Request, exc: IdNotFoundError):
    """Returns details when update/delete targets a non-existent id."""
    return JSONResponse(
        status_code=404,
        content={
            "message": str(exc),
            "table": exc.table,
            "id": exc.id,
        },
    )


@app.exception_handler(ValueError)
async def value_error_exception_handler(request: Request, exc: ValueError):
    """Returns details for invalid values (e.g. unreadable CSV files)."""
    return JSONResponse(status_code=400, content={"message": str(exc)})


@app.exception_handler(IntegrityError)
async def integrity_error_exception_handler(
    request: Request, exc: IntegrityError
):
    """Returns details when a row violates database constraints (e.g. duplicates)."""
    return JSONResponse(
        status_code=409,
        content={
            "message": "Database constraint violation",
            "detail": str(exc.orig),
        },
    )


@app.get("/")
def api_info():
    """**Basic API Information:**
    Returns basic information plus navigation links.
    """
    return {
        "name": app.title,
        "version": app.version,
        "description": app.description,
        "docs": "/docs",
        "openapi": "/openapi.json",
        "health": "/health",
    }


@app.get("/health", status_code=200)
def health_check():
    """**Health check:**
    Returns 200 with {status: ok} if the API is running
    """
    return {"status": "ok"}


@app.get("/auth/me", response_model=UserRead, tags=["Authentication"])
def auth_me(current_user: Annotated[UserRead, Depends(get_current_user)]):
    """**Get current user:**
    Returns the current user based on the provided API key.
    Requires an 'X-API-Key' header with a valid API key.
    """
    return current_user


@app.get(
    "/admin/generate-api-key",
    response_model=APIKeyHashRead,
    dependencies=[Depends(allow_roles(UserRole.admin))],
    tags=["Admin"],
)
def api_key_hash_pair() -> APIKeyHashRead:
    """**Generate API key:**
    Generates a new API key and its SHA-256 hash.
    Requires admin privileges.
    """
    return generate_api_key_hash_pair()


@app.get(
    "/data/export/table/{table_name}",
    dependencies=[
        Depends(allow_roles(UserRole.reader, UserRole.writer, UserRole.admin))
    ],
    tags=["Export"],
)
def get_table_data(
    table_name: UploadTables,
    session: Annotated[Session, Depends(get_db_session)],
    current_user: Annotated[UserRead, Depends(get_current_user)],
):
    """**Get table data:**
    Returns the rows of the specified table as CSV.
    The response schema is resolved at runtime based on the table name.
    Require at admin privileges for users table
    Require at least reader privileges for all other tables.
    """
    if table_name == UploadTables.USER and current_user.role != UserRole.admin:
        raise HTTPException(
            status_code=403,
            detail="Admin privileges required to read user data.",
        )
    if table_is_empty(session=session, table_name=table_name):
        return Response(
            content=f"Table '{table_name}' is currently empty.",
            status_code=200,
        )
    df = get_db_table(session=session, table_name=table_name)
    return Response(
        content=df.to_csv(index=False, sep=";", encoding="utf-8"),
        media_type="text/csv",
    )


@app.get(
    "/data/export/template/{table_name}",
    dependencies=[
        Depends(allow_roles(UserRole.reader, UserRole.writer, UserRole.admin))
    ],
    tags=["Export"],
)
def get_upload_template(
    table_name: UploadTables,
):
    """**Get upload template:**
    Returns a CSV template for uploading data to the specified table.
    """
    return Response(
        content=build_upload_csv_template(table_name=table_name),
        media_type="text/csv",
    )


@app.post("/data/upload/csv/{table_name}", tags=["Upload"])
def upload_file(
    table_name: UploadTables,
    upload_file: UploadFile,
    current_user: Annotated[
        User, Depends(allow_roles(UserRole.writer, UserRole.admin))
    ],
    session: Annotated[Session, Depends(get_db_session)],
):
    """**Upload data:**
    Uploads data to the specified table in Database
    and saves the uploaded files to the NAS for Logging.

    Requires writer privileges (admin for the users table).
    """
    if table_name == UploadTables.USER and current_user.role != UserRole.admin:
        raise HTTPException(
            status_code=403,
            detail="Admin privileges required to manage users.",
        )
    validate_uploaded_file(upload_file=upload_file, table_name=table_name)
    raw_df = parse_csv(upload_file=upload_file)
    prep_df = prepare_dataframe(parsed_df=raw_df, user=current_user)
    validated_rows = validate_file_content(df=prep_df, table_name=table_name)
    write_to_database(session=session, table_name=table_name, rows=validated_rows)
    upload_csv = prep_df.to_csv(index=False, sep=";", encoding="utf-8")
    write_logfile(table_name=table_name, data=upload_csv.encode("utf-8"))

    return Response(
        content=f"File {upload_file.filename}  successfully commited to Data Platform",
        status_code=200,
    )
