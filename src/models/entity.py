import enum
from sqlalchemy import Column, String, Float, JSON
from src.models.base import Base, gen_uuid, utcnow


class EntityType(str, enum.Enum):
    DOMAIN = "domain"
    SUBDOMAIN = "subdomain"
    IP = "ip"
    IP_RANGE = "ip_range"
    PERSON = "person"
    EMAIL = "email"
    ORGANIZATION = "organization"
    SERVICE = "service"
    TECHNOLOGY = "technology"
    INTERNAL_SYSTEM = "internal_system"
    CLOUD_SERVICE = "cloud_service"
    REPOSITORY = "repository"
    UNKNOWN = "unknown"


class Entity(Base):
    __tablename__ = "entities"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    entity_type = Column(String(50), nullable=False, index=True)
    name = Column(String(500), nullable=False, index=True)
    raw_value = Column(String(500), nullable=True)
    properties = Column(JSON, default=dict)
    confidence = Column(Float, default=1.0)
    source = Column(String(100), nullable=True)
    first_seen = Column(String(30), default=utcnow)
    last_seen = Column(String(30), default=utcnow)

    def __repr__(self):
        return f"<Entity({self.entity_type}) {self.name}>"
