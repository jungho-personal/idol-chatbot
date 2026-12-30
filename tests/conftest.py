"""여러 테스트가 함께 쓰는 fixture 입니다."""

import sqlite3
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.agents import tools
from app.core import config
from app.core.deps import get_llm
from app.db import connection
from app.services import chat_service
from tests.fakes import GREETING, FakeLLM, FixedDatetime


@pytest.fixture
def llm() -> FakeLLM:
    """인사 한 번으로 답하는 가짜 모델입니다. 다른 답이 필요한 테스트는 replies 를 바꿉니다."""
    return FakeLLM(replies=[GREETING])


@pytest.fixture
def client(llm: FakeLLM, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """임시 DB, 가짜 모델, 가짜 사진 저장, 정해 둔 시각을 쓰는 테스트용 서버입니다."""
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "PHOTOS_DIR", tmp_path / "photos")
    monkeypatch.setattr(tools, "draw_photo", lambda idol, scene: "test.png")
    monkeypatch.setattr(chat_service, "datetime", FixedDatetime)

    # app.main 은 불러올 때 사진 폴더를 만듭니다. 내 photos/ 를 만들지 않도록 위치를 바꾼 뒤에 불러옵니다
    from app.main import app

    monkeypatch.setitem(app.dependency_overrides, get_llm, lambda: llm)
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, login_id: str) -> dict[str, str]:
    """팬으로 가입하고 로그인해, 토큰을 담은 헤더를 돌려줍니다."""
    account = {"login_id": login_id, "password": "test-password"}
    client.post("/signup", json={**account, "nickname": "테스트팬"}).raise_for_status()
    response = client.post("/login", json=account).raise_for_status()
    return {"Authorization": f"Bearer {response.json()['token']}"}


@pytest.fixture
def fan(client: TestClient) -> dict[str, str]:
    """로그인한 팬의 헤더입니다."""
    return login(client, "fan01")


@pytest.fixture
def other_fan(client: TestClient) -> dict[str, str]:
    """로그인한 다른 팬의 헤더입니다."""
    return login(client, "fan02")


@pytest.fixture
def read_saved_chats(client: TestClient, tmp_path: Path) -> Callable[[], list[tuple[Any, ...]]]:
    """임시 DB 에 저장된 대화를 (보낸 쪽, 메시지, 사진 주소, 시각) 으로 읽는 함수입니다."""

    def read() -> list[tuple[Any, ...]]:
        db = sqlite3.connect(tmp_path / "test.db")
        try:
            return db.execute(
                "SELECT sender, message, photo_url, created_at FROM chats ORDER BY chat_number"
            ).fetchall()
        finally:
            db.close()

    return read
