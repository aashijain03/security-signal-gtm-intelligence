from datetime import date, datetime

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, utcnow


class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (UniqueConstraint("account_id", "content_hash"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    source_url: Mapped[str | None] = mapped_column(String(2000))
    source_label: Mapped[str | None] = mapped_column(String(200))
    evidence_text: Mapped[str] = mapped_column(Text)
    evidence_type: Mapped[str] = mapped_column(String(40), default="other")
    source_date: Mapped[date | None]
    retrieved_at: Mapped[datetime] = mapped_column(default=utcnow)  # import time
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    provenance: Mapped[str] = mapped_column(String(40))
    reliability_note: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    account: Mapped["Account"] = relationship(back_populates="evidence")  # noqa: F821
