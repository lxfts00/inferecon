"""LLM 结构化输出的 Pydantic Schema 定义"""

from pydantic import BaseModel, Field
from typing import Literal


class TechStackItem(BaseModel):
    name: str = Field(description="技术/产品名称")
    category: Literal[
        "language", "framework", "database", "cache",
        "message_queue", "container", "orchestration",
        "monitoring", "ci_cd", "cloud", "other"
    ] = Field(description="技术分类")
    version_hint: str | None = Field(default=None, description="JD 中提到的版本信息（如果有）")
    evidence: str = Field(description="直接引用原文中支持这一提取的句子")
    confidence: Literal["direct", "high", "medium", "low"] = Field(
        description="direct=原文直接提及; high=高度确信; medium=合理推断; low=猜测"
    )


class InternalSystem(BaseModel):
    name: str = Field(description="内部系统名称")
    likely_role: str = Field(description="推测该系统的作用")
    evidence: str = Field(description="原文依据")
    confidence: Literal["direct", "high", "medium", "low"]


class InfrastructureHint(BaseModel):
    description: str = Field(description="关于基础设施的原文描述")
    inferred_detail: str = Field(description="从该描述推断出的具体信息")
    evidence: str


class SecurityNote(BaseModel):
    observation: str = Field(description="观察到的安全相关描述")
    implication: str = Field(description="对攻击者来说这意味着什么")
    evidence: str


class JDExtractionResult(BaseModel):
    """JD 提取的完整结构化输出"""
    company_name: str | None = Field(default=None, description="公司名称（如 JD 中提及）")
    job_title: str | None = Field(default=None, description="岗位名称")
    tech_stack: list[TechStackItem] = Field(default_factory=list)
    internal_systems: list[InternalSystem] = Field(default_factory=list)
    infrastructure_hints: list[InfrastructureHint] = Field(default_factory=list)
    security_posture_notes: list[SecurityNote] = Field(default_factory=list)
    team_scale_hint: str | None = Field(default=None)
    locations: list[str] = Field(default_factory=list)
