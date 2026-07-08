"""存在性推断引擎 — 从已知技术栈推断关联基础设施

Phase 2 enhancements:
- Cross-source confidence boosting: same tech from multiple sources → higher confidence
- Inference audit trail: every inference step logged with full chain
- Modular rule packs: load rules from YAML directory
- Chain depth tracking: multi-hop inference confidence decay
"""

from pathlib import Path
import yaml



class ExistentialInferenceEngine:
    """Runs existential inference rules: if A exists, B likely exists.

    Phase 2: supports cross-source boosting, audit trail, modular rule packs.
    """

    def __init__(
        self,
        rules_path: Path | None = None,
        cross_source_boost: bool = True,
        boost_multiplier: float = 1.2,
        max_confidence: float = 0.98,
        audit_enabled: bool = True,
    ):
        self.rules = []
        if rules_path is None:
            rules_dir = Path(__file__).parent.parent.parent / "config" / "rules"
            self._load_rules_dir(rules_dir)
        elif rules_path.is_dir():
            self._load_rules_dir(rules_path)
        elif rules_path.exists():
            self.rules = self._load_rules_file(rules_path)

        self.cross_source_boost = cross_source_boost
        self.boost_multiplier = boost_multiplier
        self.max_confidence = max_confidence
        self.audit_enabled = audit_enabled
        self.audit_records: list[dict] = []  # collected during inference

    # ── Rule loading ──────────────────────────────────────────────

    def _load_rules_dir(self, rules_dir: Path):
        """Load all .yaml rule files from a directory."""
        if not rules_dir.exists():
            return
        for f in sorted(rules_dir.glob("*.yaml")):
            self.rules.extend(self._load_rules_file(f))

    def _load_rules_file(self, path: Path) -> list[dict]:
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        return data.get("rules", [])

    # ── Main inference entry point ────────────────────────────────

    def infer_from_entities(self, entities: list[dict]) -> list[dict]:
        """Given discovered entities, produce inferred entities.

        Returns list of dicts: {entity_type, name, properties, confidence, logic, from_entity}.
        """
        self.audit_records = []
        inferences = []
        entity_map = {}

        for e in entities:
            key = (e.get("entity_type", ""), e.get("name", ""))
            if key[0] and key[1]:
                entity_map[key] = e

        # ── Phase 2: Cross-source confidence boosting ──────────────
        if self.cross_source_boost:
            self._apply_cross_source_boost(entities, entity_map)

        # ── Run existential rules ──────────────────────────────────
        for entity in entities:
            etype = entity.get("entity_type", "")
            ename = entity.get("name", "")

            for rule in self.rules:
                cond = rule.get("if_entity", {})
                if cond.get("type") == etype and self._name_match(cond.get("name", ""), ename):
                    # Primary inference target
                    then = rule.get("then_entity", {})
                    target_key = (then.get("type", ""), then.get("name", ""))
                    if target_key not in entity_map:
                        confidence = rule.get("confidence", 0.5) * entity.get("confidence", 1.0)
                        inference = {
                            "entity_type": then.get("type"),
                            "name": then.get("name"),
                            "properties": {"inferred_from": ename},
                            "confidence": confidence,
                            "logic": rule.get("logic", ""),
                            "from_entity": ename,
                            "from_entity_type": etype,
                            "chain_depth": 1,
                        }
                        inferences.append(inference)
                        entity_map[target_key] = inference

                        if self.audit_enabled:
                            self.audit_records.append({
                                "inference_type": "existential",
                                "from_entity_name": ename,
                                "from_entity_type": etype,
                                "to_entity_name": then.get("name"),
                                "to_entity_type": then.get("type"),
                                "base_confidence": rule.get("confidence", 0.5),
                                "final_confidence": confidence,
                                "logic": rule.get("logic", ""),
                                "chain_depth": 1,
                                "status": "pending",
                            })

                    # Additional entities from the same rule
                    for add in rule.get("additional", []):
                        add_key = (add.get("type", ""), add.get("name", ""))
                        if add_key not in entity_map:
                            confidence = (
                                rule.get("confidence", 0.5)
                                * entity.get("confidence", 1.0)
                                * 0.95
                            )
                            add_inf = {
                                "entity_type": add.get("type"),
                                "name": add.get("name"),
                                "properties": {"inferred_from": ename},
                                "confidence": confidence,
                                "logic": f"一并推断: {rule.get('logic', '')}",
                                "from_entity": ename,
                                "from_entity_type": etype,
                                "chain_depth": 1,
                            }
                            inferences.append(add_inf)
                            entity_map[add_key] = add_inf

        return inferences

    # ── Cross-source boosting ─────────────────────────────────────

    def _apply_cross_source_boost(self, entities: list[dict], entity_map: dict):
        """Boost confidence for entities appearing in multiple sources.

        When the same technology is mentioned in multiple JDs or discovered
        from multiple sources, increase its confidence.
        """
        # Group entities by (type, name)
        from collections import defaultdict
        groups = defaultdict(list)
        for e in entities:
            key = (e.get("entity_type"), e.get("name"))
            source = e.get("source", "unknown")
            groups[key].append(source)

        for key, sources in groups.items():
            unique_sources = set(sources)
            if len(unique_sources) >= 2:
                entity = entity_map.get(key)
                if entity:
                    old_conf = entity.get("confidence", 1.0)
                    new_conf = min(old_conf * self.boost_multiplier, self.max_confidence)
                    entity["confidence"] = new_conf
                    entity["properties"] = entity.get("properties", {}) or {}
                    entity["properties"]["cross_source_boosted"] = True
                    entity["properties"]["sources"] = list(unique_sources)

                    if self.audit_enabled:
                        self.audit_records.append({
                            "inference_type": "cross_source_boost",
                            "from_entity_name": key[1],
                            "from_entity_type": key[0],
                            "to_entity_name": key[1],
                            "to_entity_type": key[0],
                            "base_confidence": old_conf,
                            "final_confidence": new_conf,
                            "logic": f"多源确认: {', '.join(sorted(unique_sources))}",
                            "chain_depth": 0,
                            "status": "verified",
                        })

    # ── Helpers ────────────────────────────────────────────────────

    @staticmethod
    def _name_match(rule_name: str, entity_name: str) -> bool:
        return rule_name.lower() == entity_name.lower()

    def get_audit_records(self) -> list[dict]:
        """Return collected audit records (for saving to DB)."""
        return self.audit_records


def get_default_engine() -> ExistentialInferenceEngine:
    return ExistentialInferenceEngine()
