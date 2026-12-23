from datetime import datetime

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, utcnow


class Signal(Base):
    __tablename__ = "signals"
    __table_args__ = (UniqueConstraint("account_id", "evidence_id", "signal_type"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidence.id"))
    signal_type: Mapped[str] = mapped_column(String(40))
    matched_phrase: Mapped[str] = mapped_column(String(200))
    points: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    evidence: Mapped["Evidence"] = relationship()  # noqa: F821
