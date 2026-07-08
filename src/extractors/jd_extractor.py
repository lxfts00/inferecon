"""招聘 JD 提取器 — 从招聘信息中提取技术栈和基础设施情报"""

from src.extractors.base import BaseExtractor, ExtractionInput, ExtractionOutput
from src.llm import structured_completion, load_prompt, format_prompt, JDExtractionResult


def _map_confidence(level: str) -> float:
    return {"direct": 1.0, "high": 0.85, "medium": 0.60, "low": 0.35}.get(level, 0.50)


class JDExtractor(BaseExtractor):
    name = "jd"
    source_type = "jd"

    def __init__(self, model: str = "claude", provider: str | None = None):
        self.model = model
        self.provider = provider

    async def extract_from_text(
        self,
        jd_text: str,
        company_name: str = "unknown",
        job_title: str = "unknown",
        source_url: str | None = None,
    ) -> ExtractionOutput:
        """从 JD 文本直接提取。"""
        input = ExtractionInput(
            source_url=source_url,
            source_type="jd",
            raw_content=jd_text,
            metadata={
                "company_name": company_name,
                "job_title": job_title,
            },
        )
        return await self.extract(input)

    async def extract(self, input: ExtractionInput) -> ExtractionOutput:
        prompt_config = load_prompt("jd_extraction")
        system, user_message = format_prompt(
            prompt_config,
            company_name=input.metadata.get("company_name", "unknown"),
            job_title=input.metadata.get("job_title", "unknown"),
            job_description=input.raw_content,
        )

        result = await structured_completion(
            system_prompt=system,
            user_message=user_message,
            model=self.model,
            provider=self.provider,
            max_tokens=4096,
        )

        tokens_input = result.pop("_tokens_input", 0)
        tokens_output = result.pop("_tokens_output", 0)
        model = result.pop("_model", None)

        # Validate and clean with pydantic
        parsed = JDExtractionResult.model_validate(result)
        structured = parsed.model_dump()

        entities, relationships = self.build_entities(structured, input)

        return ExtractionOutput(
            input=input,
            structured=structured,
            entities=entities,
            relationships=relationships,
            model_used=model,
            tokens_input=tokens_input,
            tokens_output=tokens_output,
        )

    def build_entities(
        self, structured: dict, input: ExtractionInput
    ) -> tuple[list[dict], list[dict]]:
        entities = []
        relationships = []
        org_name = structured.get("company_name") or input.metadata.get("company_name", "unknown")

        # Organization entity
        org_entity = {
            "entity_type": "organization",
            "name": org_name,
            "properties": {},
            "confidence": 1.0,
            "source": "jd",
        }
        entities.append(org_entity)
        org_ref = (org_entity["entity_type"], org_entity["name"])

        # Technology entities
        for tech in structured.get("tech_stack", []):
            tech_entity = {
                "entity_type": "technology",
                "name": tech["name"],
                "properties": {
                    "category": tech.get("category", "other"),
                    "version_hint": tech.get("version_hint"),
                },
                "confidence": _map_confidence(tech.get("confidence", "medium")),
                "source": "jd",
            }
            entities.append(tech_entity)

            relationships.append({
                "source_ref": org_ref,
                "target_ref": ("technology", tech["name"]),
                "relation_type": "uses",
                "confidence": _map_confidence(tech.get("confidence", "medium")),
                "evidence": tech.get("evidence", ""),
            })

        # Internal system entities
        for sys in structured.get("internal_systems", []):
            sys_entity = {
                "entity_type": "internal_system",
                "name": sys["name"],
                "properties": {
                    "likely_role": sys.get("likely_role", ""),
                },
                "confidence": _map_confidence(sys.get("confidence", "medium")),
                "source": "jd",
            }
            entities.append(sys_entity)

            relationships.append({
                "source_ref": org_ref,
                "target_ref": ("internal_system", sys["name"]),
                "relation_type": "uses",
                "confidence": _map_confidence(sys.get("confidence", "medium")),
                "evidence": sys.get("evidence", ""),
            })

        return entities, relationships
