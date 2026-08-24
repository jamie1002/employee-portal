"""≒ Node 版 auth.changePassword.test.js。

三組展示帳號密碼固定不可變更，改密碼「功能本身」的正確性測試改用由 admin 建立的新帳號。
"""
import pytest

NEW_HIRE_EMAIL = "newhire@demo.com"
NEW_HIRE_INITIAL_PASSWORD = "Newhire123!"
NEW_PASSWORD = "NewPass456!"


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


@pytest.fixture
async def new_hire_token(client):
    admin_token = await _login(client, "admin@demo.com", "Admin123!")
    await client.post(
        "/users", headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "新進員工", "email": NEW_HIRE_EMAIL, "role": "employee", "department_id": 1, "password": NEW_HIRE_INITIAL_PASSWORD},
    )
    return await _login(client, NEW_HIRE_EMAIL, NEW_HIRE_INITIAL_PASSWORD)


async def test_change_success(client, new_hire_token):
    res = await client.post(
        "/auth/change-password", headers={"Authorization": f"Bearer {new_hire_token}"},
        json={"oldPassword": NEW_HIRE_INITIAL_PASSWORD, "newPassword": NEW_PASSWORD},
    )
    assert res.status_code == 200


async def test_change_updates_hash_and_clears_first_login(client, new_hire_token, db):
    before = await db.fetchrow("SELECT password_hash FROM users WHERE email = $1", NEW_HIRE_EMAIL)
    await client.post(
        "/auth/change-password", headers={"Authorization": f"Bearer {new_hire_token}"},
        json={"oldPassword": NEW_HIRE_INITIAL_PASSWORD, "newPassword": NEW_PASSWORD},
    )
    after = await db.fetchrow("SELECT password_hash, is_first_login FROM users WHERE email = $1", NEW_HIRE_EMAIL)
    assert after["password_hash"] != before["password_hash"]
    assert after["is_first_login"] is False


async def test_old_password_no_longer_works(client, new_hire_token):
    await client.post(
        "/auth/change-password", headers={"Authorization": f"Bearer {new_hire_token}"},
        json={"oldPassword": NEW_HIRE_INITIAL_PASSWORD, "newPassword": NEW_PASSWORD},
    )
    res = await client.post("/auth/login", json={"email": NEW_HIRE_EMAIL, "password": NEW_HIRE_INITIAL_PASSWORD})
    assert res.status_code == 401


async def test_new_password_works_and_first_login_false(client, new_hire_token):
    await client.post(
        "/auth/change-password", headers={"Authorization": f"Bearer {new_hire_token}"},
        json={"oldPassword": NEW_HIRE_INITIAL_PASSWORD, "newPassword": NEW_PASSWORD},
    )
    res = await client.post("/auth/login", json={"email": NEW_HIRE_EMAIL, "password": NEW_PASSWORD})
    assert res.status_code == 200
    assert res.json()["user"]["is_first_login"] is False


async def test_wrong_old_password_returns_401_unchanged(client, new_hire_token, db):
    before = await db.fetchrow("SELECT password_hash FROM users WHERE email = $1", NEW_HIRE_EMAIL)
    res = await client.post(
        "/auth/change-password", headers={"Authorization": f"Bearer {new_hire_token}"},
        json={"oldPassword": "CompletelyWrong1", "newPassword": NEW_PASSWORD},
    )
    assert res.status_code == 401
    after = await db.fetchrow("SELECT password_hash FROM users WHERE email = $1", NEW_HIRE_EMAIL)
    assert after["password_hash"] == before["password_hash"]


async def test_new_password_too_short_or_no_digit_returns_400(client, new_hire_token):
    too_short = await client.post(
        "/auth/change-password", headers={"Authorization": f"Bearer {new_hire_token}"},
        json={"oldPassword": NEW_HIRE_INITIAL_PASSWORD, "newPassword": "Ab1"},
    )
    assert too_short.status_code == 400

    no_digit = await client.post(
        "/auth/change-password", headers={"Authorization": f"Bearer {new_hire_token}"},
        json={"oldPassword": NEW_HIRE_INITIAL_PASSWORD, "newPassword": "OnlyLetters"},
    )
    assert no_digit.status_code == 400


async def test_new_password_same_as_current_returns_400(client, new_hire_token):
    res = await client.post(
        "/auth/change-password", headers={"Authorization": f"Bearer {new_hire_token}"},
        json={"oldPassword": NEW_HIRE_INITIAL_PASSWORD, "newPassword": NEW_HIRE_INITIAL_PASSWORD},
    )
    assert res.status_code == 400


async def test_no_token_returns_401(client):
    res = await client.post(
        "/auth/change-password", json={"oldPassword": NEW_HIRE_INITIAL_PASSWORD, "newPassword": NEW_PASSWORD}
    )
    assert res.status_code == 401


async def test_demo_accounts_password_locked(client, db):
    cases = [
        ("admin@demo.com", "Admin123!"),
        ("manager@demo.com", "Manager123!"),
        ("employee@demo.com", "Employee123!"),
    ]
    for email, password in cases:
        before = await db.fetchrow("SELECT password_hash FROM users WHERE email = $1", email)
        token = await _login(client, email, password)

        res = await client.post(
            "/auth/change-password", headers={"Authorization": f"Bearer {token}"},
            json={"oldPassword": password, "newPassword": NEW_PASSWORD},
        )
        assert res.status_code == 403
        after = await db.fetchrow("SELECT password_hash FROM users WHERE email = $1", email)
        assert after["password_hash"] == before["password_hash"]
