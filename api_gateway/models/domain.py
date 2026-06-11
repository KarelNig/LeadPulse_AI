"""ORM models for the core domain entities: Target and Lead."""

import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api_gateway.models.base import Base


class TargetORM(Base):
    """A monitored source that the AI worker scans to discover new leads.

    Attributes:
        id:         Surrogate UUID primary key, generated client-side.
        name:       Human-readable label for this target (e.g. company name).
        keywords:   List of search keywords sent to the AI worker.
        is_active:  When False the target is paused and skipped during scans.
        created_at: UTC timestamp set by the database on INSERT.
        leads:      Back-reference to all leads discovered for this target.
    """

    __tablename__ = "targets"

    id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    keywords: Mapped[list[str]] = mapped_column(
        sa.JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    is_active: Mapped[bool] = mapped_column(
        sa.Boolean,
        nullable=False,
        default=True,
        server_default=sa.true(),
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    )

    leads: Mapped[list["LeadORM"]] = relationship(
        "LeadORM",
        back_populates="target",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<TargetORM id={self.id} name={self.name!r} active={self.is_active}>"


class LeadORM(Base):
    """A lead candidate discovered by the AI worker for a specific Target.

    Attributes:
        id:           Surrogate UUID primary key, generated client-side.
        target_id:    FK to the parent TargetORM row (CASCADE on delete).
        company_name: Name of the discovered company or organisation.
        contact_info: Raw contact string (email, phone, LinkedIn URL, etc.).
        source_url:   URL of the page where this lead was found.
        ai_score:     Relevance score assigned by the AI worker (0–100).
        created_at:   UTC timestamp set by the database on INSERT.
        target:       Back-reference to the parent TargetORM.
    """

    __tablename__ = "leads"

    id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    target_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("targets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    company_name: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    contact_info: Mapped[str] = mapped_column(sa.Text, nullable=False)
    source_url: Mapped[str] = mapped_column(sa.Text, nullable=False)
    ai_score: Mapped[int] = mapped_column(
        sa.Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    summary: Mapped[str | None] = mapped_column(sa.String, nullable=True, default=None)
    idea: Mapped[str | None] = mapped_column(sa.String, nullable=True, default=None)
    links: Mapped[list | None] = mapped_column(sa.JSON, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    )

    target: Mapped["TargetORM"] = relationship(
        "TargetORM",
        back_populates="leads",
        lazy="joined",
    )

    def __repr__(self) -> str:
        return (
            f"<LeadORM id={self.id} company={self.company_name!r}"
            f" score={self.ai_score}>"
        )
