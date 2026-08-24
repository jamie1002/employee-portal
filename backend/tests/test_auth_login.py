"""≒ Node 版 auth.login.test.js。SPEC §9.3 必測邊界：登入安全訊息一致性。"""
import jwt as pyjwt

from app.config.settings import settings


async def test_login_success_returns_token_and_user_without_password_hash(client):
    res = await client.post("/auth/login", json={"email": "employee@demo.com", "password": "Employee123!"})
    assert res.status_code == 200
    body = res.json()
    assert body["token"]
    assert body["user"]["email"] == "employee@demo.com"
    assert body["user"]["role"] == "employee"
    assert body["user"]["is_first_login"] is False
    assert "password_hash" not in body["user"]
    assert "password_hash" not in res.text


async def test_wrong_password_returns_401(client):
    res = await client.post("/auth/login", json={"email": "employee@demo.com", "password": "WrongPassword1"})
    assert res.status_code == 401


async def test_nonexistent_account_same_message_as_wrong_password(client):
    wrong_password_res = await client.post(
        "/auth/login", json={"email": "employee@demo.com", "password": "WrongPassword1"}
    )
    no_such_user_res = await client.post(
        "/auth/login", json={"email": "nobody@demo.com", "password": "WrongPassword1"}
    )
    assert no_such_user_res.status_code == 401
    assert no_such_user_res.json()["error"]["message"] == wrong_password_res.json()["error"]["message"]


async def test_missing_email_or_password_returns_400(client):
    missing_email = await client.post("/auth/login", json={"password": "x"})
    missing_password = await client.post("/auth/login", json={"email": "employee@demo.com"})
    assert missing_email.status_code == 400
    assert missing_password.status_code == 400


async def test_login_case_insensitive_email(client):
    res = await client.post("/auth/login", json={"email": "EMPLOYEE@DEMO.COM", "password": "Employee123!"})
    assert res.status_code == 200


async def test_token_payload_contains_only_expected_fields(client):
    res = await client.post("/auth/login", json={"email": "employee@demo.com", "password": "Employee123!"})
    decoded = pyjwt.decode(res.json()["token"], options={"verify_signature": False})
    assert sorted(decoded.keys()) == sorted(["department_id", "exp", "iat", "id", "role"])


async def test_forged_and_expired_tokens_return_401(client):
    forged_token = pyjwt.encode({"id": 3, "role": "employee", "department_id": 1}, "wrong-secret", algorithm="HS256")
    forged_res = await client.get("/auth/me", headers={"Authorization": f"Bearer {forged_token}"})
    assert forged_res.status_code == 401

    import time

    expired_token = pyjwt.encode(
        {"id": 3, "role": "employee", "department_id": 1, "iat": int(time.time()) - 20, "exp": int(time.time()) - 10},
        settings.JWT_SECRET,
        algorithm="HS256",
    )
    expired_res = await client.get("/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert expired_res.status_code == 401


async def test_me_without_token_or_bad_format_returns_401(client):
    no_token_res = await client.get("/auth/me")
    assert no_token_res.status_code == 401

    bad_format_res = await client.get(
        "/auth/me", headers={"Authorization": "some-token-without-bearer-prefix"}
    )
    assert bad_format_res.status_code == 401


async def test_valid_token_but_user_deleted_returns_401(client, db):
    login_res = await client.post("/auth/login", json={"email": "employee@demo.com", "password": "Employee123!"})
    await db.execute("DELETE FROM users WHERE email = $1", "employee@demo.com")

    res = await client.get("/auth/me", headers={"Authorization": f"Bearer {login_res.json()['token']}"})
    assert res.status_code == 401
