"""Declarative base shared by all SQLAlchemy ORM models."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Single declarative base for the entire api_gateway service.

    All ORM model classes must inherit from this base so that Alembic
    auto-generation and SQLAlchemy metadata stay in one place.
    """
