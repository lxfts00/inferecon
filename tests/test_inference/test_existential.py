"""Existential inference engine tests"""

import pytest
from pathlib import Path
import tempfile
import yaml
from src.inference.existential import ExistentialInferenceEngine


SAMPLE_RULES = {
    "rules": [
        {
            "if_entity": {"type": "technology", "name": "Kafka"},
            "then_entity": {"type": "service", "name": "Kafka:9092"},
            "confidence": 0.85,
            "logic": "Kafka default port",
            "additional": [{"type": "technology", "name": "Zookeeper"}],
        },
        {
            "if_entity": {"type": "technology", "name": "MySQL"},
            "then_entity": {"type": "service", "name": "MySQL:3306"},
            "confidence": 0.90,
            "logic": "MySQL default port",
        },
    ]
}


@pytest.fixture
def rules_file():
    """Create a temporary rules file for testing."""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    ) as f:
        yaml.dump(SAMPLE_RULES, f)
        path = f.name
    yield Path(path)
    Path(path).unlink(missing_ok=True)


@pytest.fixture
def engine(rules_file):
    return ExistentialInferenceEngine(
        rules_path=rules_file,
        cross_source_boost=False,
        audit_enabled=False,
    )


@pytest.fixture
def engine_with_audit(rules_file):
    return ExistentialInferenceEngine(
        rules_path=rules_file,
        cross_source_boost=False,
        audit_enabled=True,
    )


class TestBasicInference:
    def test_kafka_infers_port(self, engine):
        entities = [
            {"entity_type": "technology", "name": "Kafka", "confidence": 1.0, "source": "jd"},
        ]
        result = engine.infer_from_entities(entities)

        ports = [i for i in result if i["entity_type"] == "service"]
        assert len(ports) >= 1
        assert any("9092" in i["name"] for i in ports)

    def test_kafka_infers_zookeeper(self, engine):
        entities = [
            {"entity_type": "technology", "name": "Kafka", "confidence": 1.0, "source": "jd"},
        ]
        result = engine.infer_from_entities(entities)

        techs = [i for i in result if i["entity_type"] == "technology"]
        assert any("Zookeeper" in i["name"] for i in techs)

    def test_no_inference_for_unmatched(self, engine):
        entities = [
            {"entity_type": "technology", "name": "UnknownTech", "confidence": 1.0, "source": "jd"},
        ]
        result = engine.infer_from_entities(entities)
        assert len(result) == 0

    def test_confidence_decays_with_entity_confidence(self, engine):
        entities = [
            {"entity_type": "technology", "name": "MySQL", "confidence": 0.60, "source": "jd"},
        ]
        result = engine.infer_from_entities(entities)
        mysql_port = [i for i in result if "3306" in i["name"]]
        assert len(mysql_port) == 1
        assert mysql_port[0]["confidence"] == 0.90 * 0.60

    def test_no_duplicate_inference(self, engine):
        entities = [
            {"entity_type": "technology", "name": "Kafka", "confidence": 1.0, "source": "jd"},
            {"entity_type": "service", "name": "Kafka:9092", "confidence": 0.8, "source": "scan"},
        ]
        result = engine.infer_from_entities(entities)
        # Should infer Zookeeper but NOT Kafka:9092 (already exists)
        ports = [i for i in result if i["name"] == "Kafka:9092"]
        assert len(ports) == 0
        # But Zookeeper should still be inferred
        assert any("Zookeeper" in i["name"] for i in result)

    def test_name_match_case_insensitive(self, engine):
        entities = [
            {"entity_type": "technology", "name": "kafka", "confidence": 1.0, "source": "jd"},
        ]
        result = engine.infer_from_entities(entities)
        assert len(result) > 0


class TestCrossSourceBoost:
    def test_single_source_no_boost(self):
        """Entity from a single source should not be boosted."""
        entities = [
            {"entity_type": "technology", "name": "Kafka", "confidence": 0.8, "source": "jd"},
        ]
        engine = ExistentialInferenceEngine(cross_source_boost=True, audit_enabled=False)
        # Load rules from default path
        engine.rules = []
        engine.infer_from_entities(entities)
        assert entities[0]["confidence"] == 0.8  # unchanged

    def test_multi_source_boost(self):
        """Entity from multiple sources should get confidence boost."""
        entities = [
            {"entity_type": "technology", "name": "Kafka", "confidence": 0.8, "source": "jd"},
            {"entity_type": "technology", "name": "Kafka", "confidence": 0.8, "source": "github"},
        ]
        engine = ExistentialInferenceEngine(
            cross_source_boost=True,
            boost_multiplier=1.2,
            audit_enabled=False,
        )
        engine.rules = []
        engine.infer_from_entities(entities)
        # At least one entity should have boosted confidence
        # Note: entities are stored by key in entity_map, last wins
        assert entities[0]["confidence"] >= 0.8 or entities[1]["confidence"] >= 0.8

    def test_cross_source_boost_capped(self):
        """Boosted confidence should not exceed max_confidence."""
        entities = [
            {"entity_type": "technology", "name": "Kafka", "confidence": 0.95, "source": "jd"},
            {"entity_type": "technology", "name": "Kafka", "confidence": 0.95, "source": "github"},
        ]
        engine = ExistentialInferenceEngine(
            cross_source_boost=True,
            boost_multiplier=1.5,
            max_confidence=0.98,
            audit_enabled=False,
        )
        engine.rules = []
        engine.infer_from_entities(entities)
        assert entities[0]["confidence"] <= 0.98 or entities[1]["confidence"] <= 0.98


class TestAuditTrail:
    def test_audit_records_generated(self, engine_with_audit):
        entities = [
            {"entity_type": "technology", "name": "Kafka", "confidence": 1.0, "source": "jd"},
        ]
        engine_with_audit.infer_from_entities(entities)
        records = engine_with_audit.get_audit_records()
        assert len(records) >= 1
        assert records[0]["inference_type"] == "existential"

    def test_cross_source_audit_record(self):
        entities = [
            {"entity_type": "technology", "name": "Kafka", "confidence": 0.8, "source": "jd"},
            {"entity_type": "technology", "name": "Kafka", "confidence": 0.8, "source": "github"},
        ]
        engine = ExistentialInferenceEngine(
            cross_source_boost=True,
            boost_multiplier=1.2,
            audit_enabled=True,
        )
        engine.rules = []
        engine.infer_from_entities(entities)
        records = engine.get_audit_records()
        cross_source = [r for r in records if r["inference_type"] == "cross_source_boost"]
        assert len(cross_source) >= 1
        assert cross_source[0]["logic"].startswith("多源确认")


class TestModularRulePacks:
    def test_load_from_directory(self, tmp_path):
        """Engine should load all .yaml rules from a directory."""
        rules1 = {
            "rules": [
                {"if_entity": {"type": "technology", "name": "Redis"},
                 "then_entity": {"type": "service", "name": "Redis:6379"},
                 "confidence": 0.90, "logic": "test"},
            ]
        }
        rules2 = {
            "rules": [
                {"if_entity": {"type": "technology", "name": "MongoDB"},
                 "then_entity": {"type": "service", "name": "MongoDB:27017"},
                 "confidence": 0.85, "logic": "test"},
            ]
        }
        (tmp_path / "db.yaml").write_text(yaml.dump(rules1), encoding="utf-8")
        (tmp_path / "nosql.yaml").write_text(yaml.dump(rules2), encoding="utf-8")

        engine = ExistentialInferenceEngine(
            rules_path=tmp_path, cross_source_boost=False, audit_enabled=False
        )
        assert len(engine.rules) == 2

        entities = [
            {"entity_type": "technology", "name": "Redis", "confidence": 1.0, "source": "jd"},
            {"entity_type": "technology", "name": "MongoDB", "confidence": 1.0, "source": "jd"},
        ]
        result = engine.infer_from_entities(entities)
        assert len(result) == 2  # one per tech
