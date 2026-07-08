from sqlalchemy import Column, String, Integer, JSON, Text
from src.models.base import Base, gen_uuid, utcnow


class Extraction(Base):
    __tablename__ = "extractions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    extractor = Column(String(50), nullable=False, index=True)
    source_url = Column(String(2000), nullable=True)
    source_type = Column(String(50), nullable=False)
    raw_text_snippet = Column(Text, nullable=True)
    structured_output = Column(JSON, nullable=True)
    entities_created = Column(JSON, default=list)
    model_used = Column(String(100), nullable=True)
    tokens_used = Column(Integer, nullable=True)
    extracted_at = Column(String(30), default=utcnow)

    def __repr__(self):
        return f"<Extraction({self.extractor}) {self.source_url or 'manual'}>"
