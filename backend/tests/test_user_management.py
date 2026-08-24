"""≒ Node 版 user.management.test.js。"""


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_admin_create_user(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/users", headers={"Authorization": f"Bearer {token}"},
        json={"name": "新員工", "email": "newstaff1@demo.com", "role": "employee", "department_id": 1, "password": "Staff1234!"},
    )
    assert res.status_code == 201
    assert res.json()["user"]["is_first_login"] is True
    assert "password_hash" not in res.json()["user"]


async def test_new_account_login_is_first_login_true(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    await client.post(
        "/users", headers={"Authorization": f"Bearer {token}"},
        json={"name": "新員工", "email": "newstaff2@demo.com", "role": "employee", "department_id": 1, "password": "Staff1234!"},
    )
    login_res = await client.post("/auth/login", json={"email": "newstaff2@demo.com", "password": "Staff1234!"})
    assert login_res.status_code == 200
    assert login_res.json()["user"]["is_first_login"] is True


async def test_duplicate_email_returns_409(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/users", headers={"Authorization": f"Bearer {token}"},
        json={"name": "重複", "email": "employee@demo.com", "role": "employee", "department_id": 1, "password": "Staff1234!"},
    )
    assert res.status_code == 409


async def test_invalid_role_returns_400(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/users", headers={"Authorization": f"Bearer {token}"},
        json={"name": "角色錯誤", "email": "newstaff3@demo.com", "role": "superadmin", "department_id": 1, "password": "Staff1234!"},
    )
    assert res.status_code == 400


async def test_nonexistent_department_returns_400(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/users", headers={"Authorization": f"Bearer {token}"},
        json={"name": "部門錯誤", "email": "newstaff4@demo.com", "role": "employee", "department_id": 999, "password": "Staff1234!"},
    )
    assert res.status_code == 400


async def test_single_admin_only_on_create(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/users", headers={"Authorization": f"Bearer {token}"},
        json={"name": "第二管理者", "email": "second-admin@demo.com", "role": "admin", "department_id": None, "password": "Staff1234!"},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "SINGLE_ADMIN_ONLY"


async def test_non_admin_create_forbidden(client):
    manager_token = await _login(client, "manager@demo.com", "Manager123!")
    employee_token = await _login(client, "employee@demo.com", "Employee123!")

    manager_res = await client.post(
        "/users", headers={"Authorization": f"Bearer {manager_token}"},
        json={"name": "x", "email": "staff5@demo.com", "role": "employee", "department_id": 1, "password": "Staff1234!"},
    )
    employee_res = await client.post(
        "/users", headers={"Authorization": f"Bearer {employee_token}"},
        json={"name": "x", "email": "staff6@demo.com", "role": "employee", "department_id": 1, "password": "Staff1234!"},
    )
    assert manager_res.status_code == 403
    assert employee_res.status_code == 403


async def test_admin_update_user(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.put(
        "/users/3", headers={"Authorization": f"Bearer {token}"},
        json={"name": "改名員工", "email": "employee@demo.com", "role": "employee", "department_id": 1},
    )
    assert res.status_code == 200
    assert res.json()["user"]["name"] == "改名員工"


async def test_update_to_existing_email_returns_409(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.put(
        "/users/3", headers={"Authorization": f"Bearer {token}"},
        json={"name": "一般員工", "email": "manager@demo.com", "role": "employee", "department_id": 1},
    )
    assert res.status_code == 409


async def test_last_admin_protected(client, db):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.put(
        "/users/1", headers={"Authorization": f"Bearer {token}"},
        json={"name": "系統管理者", "email": "admin@demo.com", "role": "employee", "department_id": None},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "LAST_ADMIN_PROTECTED"

    check = await db.fetchrow("SELECT role FROM users WHERE id = 1")
    assert check["role"] == "admin"


async def test_single_admin_only_on_update(client, db):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.put(
        "/users/2", headers={"Authorization": f"Bearer {token}"},
        json={"name": "部門主管", "email": "manager@demo.com", "role": "admin", "department_id": 1},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "SINGLE_ADMIN_ONLY"

    check = await db.fetchrow("SELECT role FROM users WHERE id = 2")
    assert check["role"] == "manager"


async def test_update_extension_and_hire_date(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.put(
        "/users/3", headers={"Authorization": f"Bearer {token}"},
        json={
            "name": "一般員工", "email": "employee@demo.com", "role": "employee", "department_id": 1,
            "extension_number": "2099", "hire_date": "2020-05-01",
        },
    )
    assert res.status_code == 200
    assert res.json()["user"]["extension_number"] == "2099"
    assert res.json()["user"]["hire_date"] == "2020-05-01"


async def test_admin_delete_user_then_cannot_login(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.delete("/users/3", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code in (200, 204)

    login_res = await client.post("/auth/login", json={"email": "employee@demo.com", "password": "Employee123!"})
    assert login_res.status_code == 401


async def test_admin_delete_self_returns_400(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.delete("/users/1", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 400


async def test_delete_nonexistent_returns_404(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.delete("/users/999999", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 404


async def test_admin_list_users_no_password_hash(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get("/users", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert len(res.json()["users"]) >= 3
    assert all("password_hash" not in u for u in res.json()["users"])


async def test_manager_list_users_sees_all_company(client):
    token = await _login(client, "manager@demo.com", "Manager123!")
    res = await client.get("/users", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert len(res.json()["users"]) >= 8
    assert any(u["department_id"] == 2 for u in res.json()["users"])


async def test_manager_filter_by_department(client):
    token = await _login(client, "manager@demo.com", "Manager123!")
    res = await client.get("/users", params={"department_id": 2}, headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert all(u["department_id"] == 2 for u in res.json()["users"])


async def test_employee_list_users_sees_all_company(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/users", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert len(res.json()["users"]) >= 8


async def test_department_list_includes_manager_and_member_count(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get("/departments", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    info_dept = next(d for d in res.json()["departments"] if d["id"] == 1)
    assert info_dept["manager_name"] == "部門主管"
    assert info_dept["member_count"] >= 2


async def test_employee_as_manager_returns_400(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/departments", headers={"Authorization": f"Bearer {token}"}, json={"name": "新部門", "manager_id": 3}
    )
    assert res.status_code == 400


async def test_admin_create_department(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/departments", headers={"Authorization": f"Bearer {token}"}, json={"name": "新部門", "manager_id": 2}
    )
    assert res.status_code == 201
    assert res.json()["department"]["name"] == "新部門"


async def test_delete_department_with_members_keeps_members(client, db):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.delete("/departments/1", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200

    check = await db.fetchrow("SELECT department_id FROM users WHERE id = 3")
    assert check["department_id"] is None


async def test_non_admin_department_maintenance_forbidden(client):
    token = await _login(client, "manager@demo.com", "Manager123!")
    res = await client.post(
        "/departments", headers={"Authorization": f"Bearer {token}"}, json={"name": "不允許", "manager_id": None}
    )
    assert res.status_code == 403


async def test_new_user_gets_auto_generated_employee_no(client):
    """批次三 #22：employee_no 不接受前端傳入，由後端在 INSERT 當下自動產生。"""
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/users", headers={"Authorization": f"Bearer {token}"},
        json={
            "name": "新員工", "email": "empno1@demo.com", "role": "employee", "department_id": 1,
            "password": "Staff1234!", "employee_no": "HACKED999",
        },
    )
    assert res.status_code == 201
    assert res.json()["user"]["employee_no"] != "HACKED999"
    assert res.json()["user"]["employee_no"].startswith("EMP")


async def test_employee_no_increments_and_is_unique(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    first = await client.post(
        "/users", headers={"Authorization": f"Bearer {token}"},
        json={"name": "員工A", "email": "empno2@demo.com", "role": "employee", "department_id": 1, "password": "Staff1234!"},
    )
    second = await client.post(
        "/users", headers={"Authorization": f"Bearer {token}"},
        json={"name": "員工B", "email": "empno3@demo.com", "role": "employee", "department_id": 1, "password": "Staff1234!"},
    )
    assert first.status_code == 201 and second.status_code == 201
    first_no = first.json()["user"]["employee_no"]
    second_no = second.json()["user"]["employee_no"]
    assert first_no != second_no
    assert int(second_no[-3:]) == int(first_no[-3:]) + 1


async def test_seed_users_have_stable_employee_no(client):
    """展示種子資料的 employee_no 固定寫死在 001_seed.sql，每次重置都保持穩定（不因
    展示資料重置次數而變動，見批次三 #20/#22 對「展示效果需可預期」的共同要求）。"""
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get("/users", headers={"Authorization": f"Bearer {token}"})
    by_id = {u["id"]: u["employee_no"] for u in res.json()["users"]}
    assert by_id[1] == "EMP2026001"
    assert by_id[3] == "EMP2026003"
