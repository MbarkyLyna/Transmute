from abc import ABC, abstractmethod

from ..verify.sandbox import RunResult


class Adapter(ABC):
    """One adapter per source/target pair. The agent loop only talks to this interface."""
    name: str
    source_lang: str
    target_lang: str

    @abstractmethod
    def analyze(self, source: str, copybooks: dict | None = None): ...

    @abstractmethod
    def graph_json(self, analysis) -> dict: ...

    @abstractmethod
    def initial_messages(self, source: str, analysis, copybooks: dict | None = None) -> list[dict]: ...

    @abstractmethod
    def repair_message(self, feedback: str) -> dict: ...

    @abstractmethod
    def extract_code(self, llm_text: str) -> str: ...

    @abstractmethod
    def run_target(self, code: str, test: dict, timeout: float) -> RunResult: ...
