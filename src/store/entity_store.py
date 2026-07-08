"""实体和关系的 CRUD 操作"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from src.models.entity import Entity
from src.models.relationship import Relationship
from src.models.extraction import Extraction


async def upsert_entity(
    session: AsyncSession,
    entity_type: str,
    name: str,
    properties: dict | None = None,
    confidence: float = 1.0,
    source: str | None = None,
) -> Entity:
    """创建或更新实体（按 entity_type + name 去重）。"""
    stmt = select(Entity).where(
        Entity.entity_type == entity_type,
        Entity.name == name,
    )
    result = await session.execute(stmt)
    entity = result.scalar_one_or_none()

    if entity:
        if properties:
            existing_props = entity.properties or {}
            existing_props.update(properties)
            entity.properties = existing_props
        if confidence > (entity.confidence or 0.0):
            entity.confidence = confidence
        from src.models.base import utcnow
        entity.last_seen = utcnow()
    else:
        entity = Entity(
            entity_type=entity_type,
            name=name,
            properties=properties or {},
            confidence=confidence,
            source=source,
        )
        session.add(entity)

    await session.flush()
    return entity


async def create_relationship(
    session: AsyncSession,
    source_id: str,
    target_id: str,
    relation_type: str,
    confidence: float = 1.0,
    evidence: str | None = None,
    properties: dict | None = None,
) -> Relationship:
    """创建关系。"""
    rel = Relationship(
        source_entity_id=source_id,
        target_entity_id=target_id,
        relation_type=relation_type,
        confidence=confidence,
        evidence=evidence,
        properties=properties or {},
    )
    session.add(rel)
    await session.flush()
    return rel


async def save_extraction(
    session: AsyncSession,
    extractor: str,
    source_type: str,
    structured_output: dict,
    entities_created: list[str],
    source_url: str | None = None,
    raw_text_snippet: str | None = None,
    model_used: str | None = None,
    tokens_used: int | None = None,
) -> Extraction:
    """保存一次提取的记录。"""
    ext = Extraction(
        extractor=extractor,
        source_type=source_type,
        source_url=source_url,
        raw_text_snippet=raw_text_snippet,
        structured_output=structured_output,
        entities_created=entities_created,
        model_used=model_used,
        tokens_used=tokens_used,
    )
    session.add(ext)
    await session.flush()
    return ext


async def get_entities_by_type(session: AsyncSession, entity_type: str) -> list[Entity]:
    """按类型查询实体。"""
    stmt = select(Entity).where(Entity.entity_type == entity_type)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_all_entities(session: AsyncSession) -> list[Entity]:
    """获取所有实体。"""
    result = await session.execute(select(Entity))
    return list(result.scalars().all())
