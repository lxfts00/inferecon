import enum
from sqlalchemy import Column, String, Float, JSON, ForeignKey
from src.models.base import Base, gen_uuid, utcnow


class RelationType(str, enum.Enum):
    USES = "uses"
    OWNS = "owns"
    RESOLVES_TO = "resolves_to"
    PART_OF = "part_of"
    DEPENDS_ON = "depends_on"
    SAME_AS = "same_as"
    EXPOSES = "exposes"


class Relationship(Base):
    __tablename__ = "relationships"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    source_entity_id = Column(String(36), ForeignKey("entities.id"), nullable=False)
    target_entity_id = Column(String(36), ForeignKey("entities.id"), nullable=False)
    relation_type = Column(String(50), nullable=False)
    properties = Column(JSON, default=dict)
    confidence = Column(Float, default=1.0)
    evidence = Column(String(2000), nullable=True)
    created_at = Column(String(30), default=utcnow)

    def __repr__(self):
        return f"<Relationship {self.source_entity_id} --[{self.relation_type}]--> {self.target_entity_id}>"
