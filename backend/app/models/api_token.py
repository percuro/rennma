from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base
from app.models.user import User

SCOPE_READ = "read"
# The plan as a calendar feed, for a calendar app that keeps its key in the address
SCOPE_CALENDAR = "calendar"
# Making a one-time link for somebody the overview invites (connect_service.invite). Only for a
# connection with the household's overview, no key made by hand, and only from an instance admin
SCOPE_INVITE = "invite"
SCOPES = (SCOPE_READ, SCOPE_CALENDAR, SCOPE_INVITE)


class ApiToken(Base):
    """A key for another app (the household's overview, a shortcut): reads its owner's training days
    or, of the other kind, only the plan as a calendar; with "invite" it lets somebody in (see
    token_service). Only its hash is stored."""

    __tablename__ = "api_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    # Comma-separated
    scopes: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # None: does not expire
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    user: Mapped[User] = relationship()

    @property
    def scope_set(self) -> frozenset[str]:
        return frozenset(scope for scope in self.scopes.split(",") if scope)
