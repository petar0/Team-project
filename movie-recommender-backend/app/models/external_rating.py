"""Ratings from public datasets such as MovieLens."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ExternalRating(Base):
    """A rating by someone who is not a user of our application.

    There is no foreign key to users on purpose: these people have no email or
    password here, and their ids would collide with ours.
    """

    __tablename__ = "external_ratings"
    __table_args__ = (CheckConstraint("score BETWEEN 1 AND 10", name="score_range"),)

    source: Mapped[str] = mapped_column(String(30), primary_key=True)
    external_user_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    title_id: Mapped[int] = mapped_column(
        ForeignKey("titles.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    score: Mapped[int]
    rated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
