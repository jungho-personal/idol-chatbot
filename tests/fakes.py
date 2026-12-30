"""테스트에서 진짜 모델과 현재 시각을 대신하는 것들입니다."""

from collections.abc import Iterator
from datetime import datetime, tzinfo
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.language_models.chat_models import generate_from_stream
from langchain_core.messages import AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGenerationChunk, ChatResult
from openai import OpenAIError

# 모델이 한 번 불렸을 때 차례로 내보내는 조각입니다. 오류를 넣으면 그 자리에서 오류를 냅니다
GREETING = [AIMessageChunk("안녕, "), AIMessageChunk("반가워")]
GREETING_TEXT = "안녕, 반가워"
CALL_SEND_PHOTO = [AIMessageChunk("", tool_calls=[{"name": "send_photo", "args": {"scene": "바다"}, "id": "call-1"}])]
BROKEN = [AIMessageChunk("안녕, "), OpenAIError("테스트에서 낸 오류")]


class FakeLLM(BaseChatModel):
    """정해 둔 답을 차례로 주고, 불린 횟수를 셉니다."""

    replies: list[Any]  # 모델이 불릴 때마다 앞에서부터 하나씩 씁니다
    calls: int = 0

    @property
    def _llm_type(self) -> str:
        return "fake"

    def bind_tools(self, tools: Any, **kwargs: Any) -> Any:
        """에이전트가 도구를 알려 줄 때 부릅니다. 답이 정해져 있어 도구를 쓰지 않습니다."""
        return self

    def _stream(
        self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any
    ) -> Iterator[ChatGenerationChunk]:
        self.calls += 1
        for part in self.replies.pop(0):
            if isinstance(part, Exception):
                raise part
            yield ChatGenerationChunk(message=part)

    def _generate(
        self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any
    ) -> ChatResult:
        return generate_from_stream(self._stream(messages))


class FixedDatetime(datetime):
    """now() 가 언제나 2027년 1월 5일 20시를 돌려주는 datetime 입니다."""

    @classmethod
    def now(cls, tz: tzinfo | None = None) -> "FixedDatetime":
        return cls(2027, 1, 5, 20, 0, tzinfo=tz)
