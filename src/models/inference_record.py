"""推断审计记录 — Phase 2: 记录每一跳推断的完整链路"""

from sqlalchemy import Column, String, Float, JSON, ForeignKey
from src.models.base import Base, gen_uuid, utcnow


class InferenceRecord(Base):
    """Stores every inference step for audit and confidence recalculation."""

    __tablename__ = "inference_records"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    inference_type = Column(String(50), nullable=False, index=True)  # "existential", "cross_source", ...
    from_entity_name = Column(String(500), nullable=False)
    from_entity_type = Column(String(50), nullable=False)
    to_entity_name = Column(String(500), nullable=False)
    to_entity_type = Column(String(50), nullable=False)
    base_confidence = Column(Float, nullable=False)
    final_confidence = Column(Float, nullable=False)
    logic = Column(String(2000), nullable=True)
    status = Column(String(20), default="pending")  # pending | verified | refuted
    verification_method = Column(String(200), nullable=True)
    verification_result = Column(JSON, nullable=True)
    chain_depth = Column(Float, default=1.0)  # how many hops from original observation
    parent_inference_id = Column(String(36), ForeignKey("inference_records.id"), nullable=True)
    created_at = Column(String(30), default=utcnow)

    def __repr__(self):
        return (
            f"<Inference {self.inference_type}: {self.from_entity_name} → "
            f"{self.to_entity_name} ({self.final_confidence:.0%})>"
        )
