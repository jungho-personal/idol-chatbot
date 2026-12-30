"""대화 API 의 테스트입니다. 번호는 docs/test-plan.md 의 번호입니다."""

import json
from typing import Any

import pytest

from tests.fakes import BROKEN, CALL_SEND_PHOTO, GREETING, GREETING_TEXT

CHAT = "/idols/1/chats"  # 답을 한 번에 주는 API
STREAM = "/idols/1/chats/stream"  # 실시간 API
NOW = "2027-01-05T20:00:00"  # FixedDatetime 의 시각

both_apis = pytest.mark.parametrize("url", [CHAT, STREAM])


def read_events(text: str) -> list[tuple[str, dict[str, Any]]]:
    """SSE 응답을 (이벤트 이름, 내용) 의 목록으로 바꿉니다."""
    events = []
    for block in text.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((fields["event"], json.loads(fields["data"])))
    return events


# 1
@both_apis
def test_로그인하지_않으면_401(client, llm, url):
    response = client.post(url, json={"message": "안녕"})

    assert response.status_code == 401
    assert llm.calls == 0


# 2
@pytest.mark.parametrize("url", ["/idols/99/chats", "/idols/99/chats/stream"])
def test_없는_아이돌이면_404(client, llm, fan, url):
    response = client.post(url, json={"message": "안녕"}, headers=fan)

    assert response.status_code == 404
    assert llm.calls == 0


# 3
@both_apis
@pytest.mark.parametrize("message", ["", "   "])
def test_빈_메시지면_422(client, llm, fan, url, message):
    response = client.post(url, json={"message": message}, headers=fan)

    assert response.status_code == 422
    assert llm.calls == 0


# 4
def test_인사하면_token_done_순서(client, fan):
    response = client.post(STREAM, json={"message": "안녕"}, headers=fan)

    assert response.status_code == 200
    *tokens, done = read_events(response.text)
    assert tokens
    assert all(name == "token" for name, _ in tokens)
    assert "".join(data["text"] for _, data in tokens) == GREETING_TEXT
    assert done == ("done", {"photo_url": None})


# 5
def test_사진을_부탁하면_status_token_done_순서(client, llm, fan):
    llm.replies = [CALL_SEND_PHOTO, GREETING]

    response = client.post(STREAM, json={"message": "사진 보내 줘"}, headers=fan)

    assert response.status_code == 200
    status, *tokens, done = read_events(response.text)
    assert status == ("status", {"text": "사진을 그리고 있습니다"})
    assert tokens
    assert all(name == "token" for name, _ in tokens)
    assert done == ("done", {"photo_url": "/photos/test.png"})


# 6
@both_apis
def test_끝까지_답하면_두_줄_저장(client, llm, fan, read_saved_chats, url):
    response = client.post(url, json={"message": "안녕"}, headers=fan)

    assert response.status_code == 200
    assert llm.calls == 1  # 가짜 모델이 횟수를 제대로 세는지도 함께 확인합니다
    assert read_saved_chats() == [("user", "안녕", None, NOW), ("idol", GREETING_TEXT, None, NOW)]


# 7
def test_다른_팬에게_대화가_보이지_않음(client, llm, fan, other_fan):
    llm.replies = [GREETING, GREETING]
    client.post(CHAT, json={"message": "한 번에 받기"}, headers=fan)
    client.post(STREAM, json={"message": "실시간으로 받기"}, headers=fan)

    mine = client.get(CHAT, headers=fan)
    others = client.get(CHAT, headers=other_fan)

    assert [chat["message"] for chat in mine.json()] == [
        "한 번에 받기",
        GREETING_TEXT,
        "실시간으로 받기",
        GREETING_TEXT,
    ]
    assert others.status_code == 200
    assert others.json() == []


# 8
def test_모델_오류면_저장하지_않음_한_번에_받기(client, llm, fan, read_saved_chats):
    llm.replies = [BROKEN]

    response = client.post(CHAT, json={"message": "안녕"}, headers=fan)

    assert response.status_code == 502
    assert read_saved_chats() == []


# 8
def test_모델_오류면_저장하지_않음_실시간(client, llm, fan, read_saved_chats):
    llm.replies = [BROKEN]

    response = client.post(STREAM, json={"message": "안녕"}, headers=fan)

    # 글을 보내던 중이라 상태 코드는 200 이고, done 없이 끝난 것으로 오류를 압니다
    assert [name for name, _ in read_events(response.text)] == ["token"]
    assert read_saved_chats() == []
