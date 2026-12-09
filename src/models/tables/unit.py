"""SQL Model and Pydantic models for the units table."""

from sqlmodel import TEXT, Field, SQLModel

from src.models.base import AutoIncrementBase, DataOwnershipBase, Delete, Insert, Update


class UnitBase(SQLModel):
    """Base SQL model for the unit table"""

    name: str = Field(sa_type=TEXT, unique=True)
    code: str = Field(sa_type=TEXT, unique=True)
    description: str = Field(sa_type=TEXT)
    doc_path: str | None = Field(default=None, sa_type=TEXT)


class UnitInsert(UnitBase, Insert):
    """For inserting the id is not needed, as it will be auto-generated."""


class UnitUpdate(Update):
    """For updating id, mode and at least one mutable field are needed."""

    name: str | None = Field(default=None, sa_type=TEXT, unique=True)
    code: str | None = Field(default=None, sa_type=TEXT, unique=True)
    description: str | None = Field(default=None, sa_type=TEXT)
    doc_path: str | None = Field(default=None, sa_type=TEXT)


class UnitDelete(Delete):
    """For deleting a Unit, only the id is needed."""


class Unit(AutoIncrementBase, DataOwnershipBase, UnitBase, table=True):
    """SQLModel model for the unit table."""

    __tablename__ = "units"
