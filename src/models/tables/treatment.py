"""SQL Model and Pydantic models for the treatments table."""

from sqlmodel import TEXT, Field, SQLModel

from src.models.base import AutoIncrementBase, DataOwnershipBase, Delete, Insert, Update


class TreatmentBase(SQLModel):
    """Base SQL model for the treatment table"""

    name: str = Field(sa_type=TEXT, unique=True)
    code: str = Field(sa_type=TEXT, unique=True)
    description: str = Field(sa_type=TEXT)
    doc_path: str | None = Field(default=None, sa_type=TEXT)


class TreatmentInsert(TreatmentBase, Insert):
    """For inserting the id is not needed, as it will be auto-generated."""


class TreatmentUpdate(Update):
    """For updating id, mode and at least one mutable field are needed."""

    name: str | None = Field(default=None, sa_type=TEXT, unique=True)
    code: str | None = Field(default=None, sa_type=TEXT, unique=True)
    description: str | None = Field(default=None, sa_type=TEXT)
    doc_path: str | None = Field(default=None, sa_type=TEXT)


class TreatmentDelete(Delete):
    """For deleting a Treatment, only the id is needed."""


class Treatment(AutoIncrementBase, DataOwnershipBase, TreatmentBase, table=True):
    """SQLModel model for the treatment table."""

    __tablename__ = "treatments"
