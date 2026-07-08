"""提取器抽象基类"""

from abc import ABC, abstractmethod
from pydantic import BaseModel


class ExtractionInput(BaseModel):
    """单个提取任务的输入"""
    source_url: str | None = None
    source_type: str
    raw_content: str
    metadata: dict = {}


class ExtractionOutput(BaseModel):
    """单个提取任务的输出"""
    input: ExtractionInput
    structured: dict
    entities: list[dict]
    relationships: list[dict]
    model_used: str | None = None
    tokens_input: int = 0
    tokens_output: int = 0


class BaseExtractor(ABC):
    name: str
    source_type: str

    @abstractmethod
    async def extract(self, input: ExtractionInput) -> ExtractionOutput:
        """对单个输入执行结构化提取。"""
        ...

    @abstractmethod
    def build_entities(self, structured: dict, input: ExtractionInput) -> tuple[list[dict], list[dict]]:
        """将提取结果转化为 Entity 和 Relationship。"""
        ...
