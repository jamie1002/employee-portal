"""≒ Node 版 errorHandler.test.js。錯誤轉譯：PostgreSQL 錯誤碼與未預期例外。"""
import asyncpg
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.middleware.errors import register_exception_handlers
from app.utils.app_error import AppError
from app.utils.json_response import CustomJSONResponse


def _build_test_app() -> FastAPI:
    test_app = FastAPI(default_response_class=CustomJSONResponse)
    register_exception_handlers(test_app)

    @test_app.get("/unique-violation")
    async def _unique_violation():
        raise asyncpg.UniqueViolationError("duplicate key value violates unique constraint")

    @test_app.get("/exclusion-violation")
    async def _exclusion_violation():
        raise asyncpg.ExclusionViolationError("conflicting key value violates exclusion constraint")

    @test_app.get("/foreign-key-violation")
    async def _fk_violation():
        raise asyncpg.ForeignKeyViolationError("insert or update violates foreign key constraint")

    @test_app.get("/app-error")
    async def _app_error():
        raise AppError(403, "你沒有權限執行此操作。", "FORBIDDEN")

    @test_app.get("/unexpected")
    async def _unexpected():
        raise RuntimeError("SELECT * FROM secret_table WHERE 1=1")

    return test_app


@pytest.fixture
async def error_client():
    transport = ASGITransport(app=_build_test_app(), raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


async def test_unique_violation_maps_to_409(error_client):
    res = await error_client.get("/unique-violation")
    assert res.status_code == 409
    assert "select" not in res.json()["error"]["message"].lower()
    assert "constraint" not in res.json()["error"]["message"].lower()


async def test_exclusion_violation_maps_to_409(error_client):
    res = await error_client.get("/exclusion-violation")
    assert res.status_code == 409


async def test_foreign_key_violation_maps_to_400(error_client):
    res = await error_client.get("/foreign-key-violation")
    assert res.status_code == 400


async def test_app_error_uses_its_status_code(error_client):
    res = await error_client.get("/app-error")
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "FORBIDDEN"


async def test_unexpected_error_returns_500_without_leaking_details(error_client):
    res = await error_client.get("/unexpected")
    assert res.status_code == 500
    assert "select" not in res.text.lower()
    assert "secret_table" not in res.text.lower()
    assert "select" not in res.json()["error"]["message"].lower()
