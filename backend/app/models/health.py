"""Illness, injury and period, as the person enters them. Nobody else sees these, and nothing here is
guessed from measured values.

Everything about an entry is sealed like the Garmin key (app/services/secret_box.py), also what kind
it is: a backup shows that there are entries, not what they say. The service that reads and writes
them is app/services/health_service.py.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class HealthEntry(Base):
    __tablename__ = "health_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    sealed: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
