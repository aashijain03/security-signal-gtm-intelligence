from datetime import datetime

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, utcnow


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_name: Mapped[str] = mapped_column(String(200))
    normalized_name: Mapped[str] = mapped_column(String(200), index=True)
    domain: Mapped[str | None] = mapped_column(String(500))  # as supplied
    normalized_domain: Mapped[str | None] = mapped_column(String(253), unique=True, index=True)
    industry: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    country: Mapped[str | None] = mapped_column(String(80))
    employee_count: Mapped[int | None]
    priority_score: Mapped[int] = mapped_column(default=0)
    priority_band: Mapped[str] = mapped_column(String(10), default="Low")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
    last_researched_at: Mapped[datetime | None]

    evidence: Mapped[list["Evidence"]] = relationship(  # noqa: F821
        back_populates="account", cascade="all, delete-orphan", order_by="Evidence.id"
    )
    signals: Mapped[list["Signal"]] = relationship(  # noqa: F821
        cascade="all, delete-orphan", order_by="Signal.id"
    )
    research_runs: Mapped[list["ResearchRun"]] = relationship(  # noqa: F821
        cascade="all, delete-orphan", order_by="ResearchRun.id"
    )

    @property
    def is_illustrative(self) -> bool:
        return (self.normalized_domain or "").endswith(".example") or any(
            e.provenance == "illustrative_sample" for e in self.evidence
        )
