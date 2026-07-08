"""JD Extractor unit tests"""

from src.extractors.jd_extractor import JDExtractor, _map_confidence


class TestConfidenceMapping:
    def test_direct(self):
        assert _map_confidence("direct") == 1.0

    def test_high(self):
        assert _map_confidence("high") == 0.85

    def test_medium(self):
        assert _map_confidence("medium") == 0.60

    def test_low(self):
        assert _map_confidence("low") == 0.35

    def test_unknown(self):
        assert _map_confidence("whatever") == 0.50


class TestJDExtractorBuildEntities:
    def test_build_entities_empty(self):
        extractor = JDExtractor()
        structured = {
            "company_name": "Test Corp",
            "tech_stack": [],
            "internal_systems": [],
            "infrastructure_hints": [],
            "security_posture_notes": [],
            "team_scale_hint": None,
            "locations": [],
        }
        from src.extractors.base import ExtractionInput

        entities, relationships = extractor.build_entities(
            structured,
            ExtractionInput(source_type="jd", raw_content="test", metadata={}),
        )

        assert len(entities) == 1  # org entity only
        assert entities[0]["entity_type"] == "organization"
        assert entities[0]["name"] == "Test Corp"
        assert len(relationships) == 0

    def test_build_entities_with_tech(self):
        extractor = JDExtractor()
        structured = {
            "company_name": "Acme Inc",
            "tech_stack": [
                {
                    "name": "PostgreSQL",
                    "category": "database",
                    "version_hint": "15",
                    "evidence": "熟练使用 PostgreSQL 15",
                    "confidence": "direct",
                },
                {
                    "name": "Kubernetes",
                    "category": "orchestration",
                    "version_hint": None,
                    "evidence": "有 K8s 集群运维经验",
                    "confidence": "high",
                },
            ],
            "internal_systems": [],
            "infrastructure_hints": [],
            "security_posture_notes": [],
            "locations": [],
        }
        from src.extractors.base import ExtractionInput

        entities, relationships = extractor.build_entities(
            structured,
            ExtractionInput(source_type="jd", raw_content="test", metadata={}),
        )

        # 1 org + 2 tech = 3 entities
        assert len(entities) == 3
        tech_names = [e["name"] for e in entities if e["entity_type"] == "technology"]
        assert "PostgreSQL" in tech_names
        assert "Kubernetes" in tech_names

        # 2 relationships (org uses each tech)
        assert len(relationships) == 2
        assert relationships[0]["relation_type"] == "uses"

    def test_direct_confidence_maps_to_1(self):
        extractor = JDExtractor()
        structured = {
            "company_name": "Acme",
            "tech_stack": [
                {
                    "name": "React",
                    "category": "framework",
                    "version_hint": None,
                    "evidence": "使用 React 开发",
                    "confidence": "direct",
                },
            ],
            "internal_systems": [],
            "infrastructure_hints": [],
            "security_posture_notes": [],
            "locations": [],
        }
        from src.extractors.base import ExtractionInput

        entities, _ = extractor.build_entities(
            structured,
            ExtractionInput(source_type="jd", raw_content="test", metadata={}),
        )

        tech = [e for e in entities if e["entity_type"] == "technology"][0]
        assert tech["confidence"] == 1.0

    def test_low_confidence(self):
        extractor = JDExtractor()
        structured = {
            "company_name": "Acme",
            "tech_stack": [
                {
                    "name": "MaybeRedis",
                    "category": "cache",
                    "version_hint": None,
                    "evidence": "了解缓存技术",
                    "confidence": "low",
                },
            ],
            "internal_systems": [],
            "infrastructure_hints": [],
            "security_posture_notes": [],
            "locations": [],
        }
        from src.extractors.base import ExtractionInput

        entities, _ = extractor.build_entities(
            structured,
            ExtractionInput(source_type="jd", raw_content="test", metadata={}),
        )

        tech = [e for e in entities if e["entity_type"] == "technology"][0]
        assert tech["confidence"] == 0.35

    def test_build_entities_with_internal_systems(self):
        extractor = JDExtractor()
        structured = {
            "company_name": "Acme",
            "tech_stack": [],
            "internal_systems": [
                {
                    "name": "Phoenix-OMS",
                    "likely_role": "订单管理系统",
                    "evidence": "维护 Phoenix-OMS 系统",
                    "confidence": "direct",
                },
            ],
            "infrastructure_hints": [],
            "security_posture_notes": [],
            "locations": [],
        }
        from src.extractors.base import ExtractionInput

        entities, relationships = extractor.build_entities(
            structured,
            ExtractionInput(source_type="jd", raw_content="test", metadata={}),
        )

        assert len(entities) == 2  # org + 1 internal system
        sys_entities = [e for e in entities if e["entity_type"] == "internal_system"]
        assert sys_entities[0]["name"] == "Phoenix-OMS"
        assert sys_entities[0]["properties"]["likely_role"] == "订单管理系统"
        assert len(relationships) == 1

    def test_company_name_fallback_to_metadata(self):
        extractor = JDExtractor()
        structured = {
            "company_name": None,
            "tech_stack": [],
            "internal_systems": [],
            "infrastructure_hints": [],
            "security_posture_notes": [],
            "locations": [],
        }
        from src.extractors.base import ExtractionInput

        entities, _ = extractor.build_entities(
            structured,
            ExtractionInput(
                source_type="jd",
                raw_content="test",
                metadata={"company_name": "Fallback Corp"},
            ),
        )

        assert entities[0]["name"] == "Fallback Corp"
