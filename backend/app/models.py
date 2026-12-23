from datetime import datetime, timezone
from sqlalchemy import String, Integer, DateTime, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base
from sqlalchemy import ForeignKey, UniqueConstraint, JSON, Text

class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('fan', 'admin')", name="valid_user_role"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(10), default="fan")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
class Match(Base):
    __tablename__ = "matches"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    seq: Mapped[int] = mapped_column(Integer, default=0)
    state: Mapped[dict] = mapped_column(JSON)

class Ball(Base):
    __tablename__ = "balls"
    __table_args__ = (UniqueConstraint("match_id", "seq", name="unique_match_sequence"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[str] = mapped_column(ForeignKey("matches.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    cycle: Mapped[int] = mapped_column(Integer)
    innings: Mapped[int] = mapped_column(Integer)
    over: Mapped[int] = mapped_column(Integer)
    payload: Mapped[dict] = mapped_column(JSON)
    commentary: Mapped[str | None] = mapped_column(Text, nullable=True)