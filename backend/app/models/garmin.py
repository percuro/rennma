"""A person's connection to Garmin's Personal API: their key, today's token, how far the import is.

Key and token are stored encrypted (app.services.secret_box, key from SECRETS_KEY), so a copy of
the database alone does not give them away. Only the key's last characters are kept in clear text,
as a hint that tells two keys apart.
"""

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class GarminLink(Base):
    __tablename__ = "garmin_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    secret: Mapped[str] = mapped_column(Text, nullable=False)
    hint: Mapped[str] = mapped_column(String(8), nullable=False)
    # As the person entered it: Garmin shows the date when the key is made, the API does not tell it
    expires_on: Mapped[date] = mapped_column(Date, nullable=False)
    # Garmin refused the key: nothing is asked until the person enters another one
    refused: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    # The token of the day, made from the key; kept so a restart does not ask for another one
    token: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # The import of everything older, newest first: all activities after this day are here
    backfill_before: Mapped[date | None] = mapped_column(Date, nullable=True)
    backfill_done: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")

    # Sleep, HRV and the other values of the days are here up to and with this day
    days_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    # The person's heart rate zones (garmin_days.ZONE_FIELDS), for the targets of the plan
    heart_zones: Mapped[dict | None] = mapped_column(JSON(none_as_null=True), nullable=True)

    # "Sync now" was pressed
    requested_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Why the last attempt failed (a code the interface translates), and when to try again at the earliest
    # At the start of an attempt it is emptied: no error and no sync since the attempt = unfinished
    last_error: Mapped[str | None] = mapped_column(String(40), nullable=True)
    not_before: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    @property
    def asked(self) -> bool:
        """ "Sync now" was pressed and no attempt has started since."""
        return self.requested_at is not None and (
            self.last_attempt_at is None or self.requested_at > self.last_attempt_at
        )

    @property
    def unfinished(self) -> bool:
        """An attempt is under way, or was cut off by a restart."""
        return (
            self.last_attempt_at is not None
            and self.last_error is None
            and (self.last_sync_at is None or self.last_sync_at < self.last_attempt_at)
        )
