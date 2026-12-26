"""Private import audit and durable deduplication keys."""
import uuid
from sqlalchemy import ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.base import CreatedAtMixin

class PropertyImportBatch(CreatedAtMixin, Base):
    __tablename__ = "property_import_batches"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    imported: Mapped[int] = mapped_column(Integer)
    skipped: Mapped[int] = mapped_column(Integer)
    published: Mapped[int] = mapped_column(Integer)

class PropertyImportKey(Base):
    __tablename__ = "property_import_keys"
    fingerprint: Mapped[str] = mapped_column(String(64), primary_key=True)
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"), index=True)
