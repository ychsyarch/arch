import os
import json
from pathlib import Path

# Force an isolated SQLite file before importing the application. Never inherit a deployment DB URL.
os.environ["JWT_SECRET"] = "test-secret-key-please-use-longer-than-32"
os.environ["DATABASE_URL"] = "sqlite:///./test_ych.db"
os.environ["AUTO_MIGRATE"] = "false"
os.environ["CORS_ORIGINS"] = "http://localhost:5500,http://127.0.0.1:5500"

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import Base, engine, SessionLocal
from app.models import User, Work, WorkProgress
from app.security import hash_password

ADMIN_PASSWORD = "admin-password-123"
STAFF_PASSWORD = "staff-password-123"
ORIGIN = "http://localhost:5500"


@pytest.fixture(autouse=True)
def isolated_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = SessionLocal()
    public = Work(
        work_code="A1",
        title="Public",
        city="Yilan County",
        work_type="House",
        town="Yilan",
        is_published=True,
        area=1000,
        floors=2,
        preferences={
            "外觀風格": "現代",
            "使用成員：夫妻生活": "有",
            "空間品質：採光": "有",
            "空間使用：庭院": "有",
        },
        public_data={"summary": "public summary"},
        internal_data={"private": "staff only"},
    )
    hidden = Work(
        work_code="B1",
        title="Secret",
        work_type="House",
        town="Yilan",
        is_published=False,
        area=1500,
        floors=3,
        preferences={},
        public_data={"summary": "hidden"},
        internal_data={"private": "secret"},
    )
    db.add_all(
        [
            User(
                username="admin",
                email="a@test.local",
                password_hash=hash_password(ADMIN_PASSWORD),
                role="admin",
            ),
            User(
                username="staff",
                email="s@test.local",
                password_hash=hash_password(STAFF_PASSWORD),
                role="staff",
            ),
            public,
            hidden,
        ]
    )
    db.flush()
    db.add_all(
        [
            WorkProgress(
                work=public, name="Design", content="public update", is_public=True
            ),
            WorkProgress(
                work=public, name="Internal", content="private update", is_public=False
            ),
        ]
    )
    db.commit()
    db.close()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def login(c, username="admin", password=ADMIN_PASSWORD):
    response = c.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    assert response.status_code == 200
    return response


def write_headers(c):
    return {"x-csrf-token": c.cookies.get("ych_csrf"), "origin": ORIGIN}


def test_public_works_hide_internal_fields_and_progress(client):
    rows = client.get("/api/works").json()
    assert [row["work_code"] for row in rows] == ["A1"]
    assert "internal_data" not in rows[0] and "preferences" not in rows[0]
    assert client.get("/api/works/code/B1").status_code == 404
    assert client.get("/api/works/2").status_code == 404
    updates = client.get("/api/works/1/progress").json()
    assert [x["name"] for x in updates] == ["Design"]


def test_auth_login_me_logout_and_revocation(client):
    assert client.get("/api/auth/me").status_code == 401
    assert (
        client.post(
            "/api/auth/login", json={"username": "admin", "password": "wrong"}
        ).status_code
        == 401
    )
    login(client, "admin")
    assert client.get("/api/auth/me").json()["role"] == "admin"
    assert (
        client.post("/api/auth/logout", headers=write_headers(client)).status_code
        == 200
    )
    assert client.get("/api/auth/me").status_code == 401


def test_disabled_account_cannot_login(client):
    db = SessionLocal()
    user = db.query(User).filter_by(username="admin").one()
    user.is_active = False
    db.commit()
    db.close()
    assert (
        client.post(
            "/api/auth/login", json={"username": "admin", "password": ADMIN_PASSWORD}
        ).status_code
        == 401
    )


def test_staff_can_search_compare_and_view_internal_but_not_admin(client):
    login(client, "staff", STAFF_PASSWORD)
    assert len(client.get("/api/staff/works?q=Secret").json()) == 1
    assert client.get("/api/staff/works/2").json()["internal_data"] == {
        "private": "secret"
    }
    assert len(client.post("/api/staff/compare", json={"work_ids": [1, 2]}).json()) == 2
    design_candidates = client.get("/api/matching/design-candidates").json()
    assert any(row["work_code"] == "B1" for row in design_candidates)
    assert client.get("/api/admin/works").status_code == 403
    assert (
        client.post(
            "/api/admin/works", json={"work_code": "X", "title": "x"}
        ).status_code
        == 403
    )


def test_employee_submission_creates_private_pending_review_and_admin_can_decide(
    client,
):
    login(client, "staff", STAFF_PASSWORD)
    work = {
        "work_code": "STAFF-NEW",
        "title": "Employee submission",
        "city": "宜蘭縣",
        "town": "宜蘭市",
        "work_type": "住宅",
        "is_published": True,
        "internal_data": {"staff_note": "private"},
    }
    created = client.post("/api/staff/works", headers=write_headers(client), json=work)
    assert created.status_code == 201 and created.json()["is_published"] is False
    submissions = client.get("/api/staff/submissions").json()
    assert len(submissions) == 1 and submissions[0]["status"] == "pending"
    assert submissions[0]["submitted_by"] == "staff"
    assert client.get("/api/admin/reviews?status=pending").status_code == 403
    assert (
        client.patch(
            "/api/admin/reviews/1",
            headers=write_headers(client),
            json={"status": "approved"},
        ).status_code
        == 403
    )
    login(client, "admin", ADMIN_PASSWORD)
    pending = client.get("/api/admin/reviews?status=pending").json()
    assert len(pending) == 1 and pending[0]["work_code"] == "STAFF-NEW"
    rejected = client.patch(
        f"/api/admin/reviews/{pending[0]['id']}",
        headers=write_headers(client),
        json={"status": "returned", "return_reason": "請補充基地資料"},
    )
    assert rejected.status_code == 200 and rejected.json()["status"] == "returned"
    assert (
        client.patch(
            f"/api/admin/reviews/{pending[0]['id']}",
            headers=write_headers(client),
            json={"status": "approved"},
        ).status_code
        == 409
    )
    assert client.get("/api/admin/reviews?status=pending").json() == []
    login(client, "staff", STAFF_PASSWORD)
    result = client.get("/api/staff/submissions").json()[0]
    assert (
        result["status"] == "returned" and result["return_reason"] == "請補充基地資料"
    )
    work_id = result["work_id"]
    assert client.get(f"/api/staff/submissions/{work_id}").json()["title"] == work[
        "title"
    ]
    edited = client.patch(
        f"/api/staff/submissions/{work_id}",
        headers=write_headers(client),
        json={"title": "Employee submission revised", "is_published": True},
    )
    assert edited.status_code == 200
    assert edited.json()["title"] == "Employee submission revised"
    assert edited.json()["is_published"] is False
    assert client.get("/api/staff/submissions").json()[0]["status"] == "pending"
    assert client.patch(
        f"/api/staff/submissions/{work_id}",
        headers=write_headers(client),
        json={"title": "Unauthorized second edit"},
    ).status_code == 404
    login(client, "admin", ADMIN_PASSWORD)
    pending_again = client.get("/api/admin/reviews?status=pending").json()
    assert len(pending_again) == 1
    assert pending_again[0]["work_id"] == work_id
    assert pending_again[0]["title"] == "Employee submission revised"


def test_employee_submission_requires_admin_decision_and_public_works_remain_sanitized(
    client,
):
    login(client, "staff", STAFF_PASSWORD)
    work = {
        "work_code": "STAFF-PRIVATE",
        "title": "Not public",
        "is_published": True,
        "internal_data": {"secret": "note"},
    }
    created = client.post("/api/staff/works", headers=write_headers(client), json=work)
    assert created.status_code == 201 and created.json()["is_published"] is False
    assert client.get("/api/works").json() == [client.get("/api/works").json()[0]]
    assert all(
        row["work_code"] != "STAFF-PRIVATE" for row in client.get("/api/works").json()
    )


def test_employee_can_delete_only_own_returned_submission(client):
    login(client, "staff", STAFF_PASSWORD)
    created = client.post(
        "/api/staff/works",
        headers=write_headers(client),
        json={"work_code": "STAFF-DELETE", "title": "Delete me"},
    )
    assert created.status_code == 201
    review = client.get("/api/staff/submissions").json()[0]
    login(client, "admin", ADMIN_PASSWORD)
    assert client.patch(
        f"/api/admin/reviews/{review['id']}",
        headers=write_headers(client),
        json={"status": "returned", "return_reason": "請修改"},
    ).status_code == 200
    login(client, "staff", STAFF_PASSWORD)
    assert client.delete(
        f"/api/staff/submissions/{review['work_id']}",
        headers=write_headers(client),
    ).status_code == 204
    assert client.get("/api/staff/submissions").json() == []


def test_admin_approval_does_not_publish_submission_and_staff_compare_preserves_order(
    client,
):
    login(client, "staff", STAFF_PASSWORD)
    headers = write_headers(client)
    for code in ("SUB-A", "SUB-B"):
        response = client.post(
            "/api/staff/works",
            headers=headers,
            json={"work_code": code, "title": code, "is_published": True},
        )
        assert response.status_code == 201 and response.json()["is_published"] is False
    comparison = client.post("/api/staff/compare", json={"work_ids": [3, 4, 1, 2]})
    assert comparison.status_code == 200
    assert [row["id"] for row in comparison.json()] == [3, 4, 1, 2]
    login(client, "admin", ADMIN_PASSWORD)
    review = client.get("/api/admin/reviews?status=pending").json()[0]
    approved = client.patch(
        f"/api/admin/reviews/{review['id']}",
        headers=write_headers(client),
        json={"status": "approved"},
    )
    assert approved.status_code == 200 and approved.json()["status"] == "approved"
    work = client.get("/api/admin/works").json()
    assert (
        next(row for row in work if row["work_code"] == review["work_code"])[
            "is_published"
        ]
        is False
    )


def test_staff_progress_can_be_saved_without_publication_control(client):
    login(client, "staff", STAFF_PASSWORD)
    headers = write_headers(client)
    created = client.post(
        "/api/staff/works/1/progress",
        headers=headers,
        json={"name": "Site visit", "content": "Notes", "progress_date": "2026-12-10"},
    )
    assert created.status_code == 201 and created.json()["is_public"] is False
    progress_id = created.json()["id"]
    updated = client.patch(
        f"/api/staff/progress/{progress_id}",
        headers=headers,
        json={"content": "Updated notes", "is_public": True},
    )
    assert updated.status_code == 200 and updated.json()["content"] == "Updated notes"
    assert updated.json()["is_public"] is False
    assert client.get("/api/works/1/progress").json() == [
        {
            "id": 1,
            "name": "Design",
            "content": "public update",
            "progress_date": None,
            "is_public": True,
        }
    ]


def test_recommendation_scoring_filter_and_top_three(client):
    response = client.post(
        "/api/matching/recommend",
        json={
            "area_band": 1,
            "floors": 2,
            "style": "現代",
            "member": "夫妻生活",
            "qualities": ["採光"],
            "spaces": ["庭院"],
        },
    )
    assert response.status_code == 200
    assert response.json()[0]["score"] == 12
    assert "庭院 +2" in response.json()[0]["reasons"]
    assert "庭院" in response.json()[0]["matched_conditions"]
    assert response.json()[0]["work"]["work_code"] == "A1"
    assert (
        client.get("/api/matching/candidates?kind=House&town=Yilan").json()[0][
            "work_code"
        ]
        == "A1"
    )
    assert (
        client.post("/api/matching/recommend", json={"area_band": 9}).status_code == 422
    )
    repeated = client.post(
        "/api/matching/recommend",
        json={"spaces": ["庭院", "庭院"], "qualities": ["採光", "採光"]},
    ).json()
    assert repeated[0]["score"] == 4
    assert repeated[0]["reasons"].count("庭院 +2") == 1


def test_recommendation_city_town_space_and_floor_range(client):
    db = SessionLocal()
    db.add(
        Work(
            work_code="A2",
            title="Same town elsewhere",
            city="Taipei",
            town="Yilan",
            work_type="House",
            is_published=True,
            area=1000,
            floors=4,
            preferences={"空間使用：庭院": "無"},
            public_data={"summary": "public"},
            internal_data={"private": "do not expose"},
        )
    )
    db.commit()
    db.close()
    both = client.post(
        "/api/matching/recommend",
        json={
            "city": "Yilan County",
            "town": "Yilan",
            "kind": "House",
            "spaces": ["庭院"],
        },
    ).json()
    assert [x["work"]["work_code"] for x in both] == ["A1"]
    assert both[0]["score"] == 2
    only_other_city = client.post(
        "/api/matching/recommend",
        json={"city": "Taipei", "town": "Yilan", "kind": "House", "spaces": ["庭院"]},
    ).json()
    assert [x["work"]["work_code"] for x in only_other_city] == ["A2"]
    assert "庭院" not in only_other_city[0]["matched_conditions"]
    assert only_other_city[0]["score"] == 0
    range_rows = client.post(
        "/api/matching/recommend", json={"floors_min": 3, "floors_max": 5}
    ).json()
    assert [row["work"]["work_code"] for row in range_rows] == ["A2"]


def test_public_compare_only_returns_published_public_fields(client):
    db = SessionLocal()
    db.add(
        Work(
            work_code="C3",
            title="Second public",
            city="Yilan County",
            town="Luodong",
            is_published=True,
            public_data={"summary": "also public"},
        )
    )
    db.commit()
    db.close()
    assert (
        client.post("/api/works/compare", json={"work_ids": [1, 2]}).status_code == 404
    )
    response = client.post("/api/works/compare", json={"work_ids": [1, 1]})
    assert response.status_code == 422
    response = client.post("/api/works/compare", json={"work_ids": [1, 3]})
    assert response.status_code == 200
    row = response.json()[0]
    assert row["work_code"] == "A1" and row["image_url"] is None
    assert row["public_data"] == {"summary": "public summary"}
    assert (
        "internal_data" not in row
        and "preferences" not in row
        and "confirmation_status" not in row
    )
    assert client.post("/api/works/compare", json={"work_ids": [1]}).status_code == 422
    assert (
        client.post(
            "/api/works/compare", json={"work_ids": [1, 1, 1, 1, 1]}
        ).status_code
        == 422
    )


def test_csrf_origin_allowlist_includes_both_local_frontend_hosts(client):
    login(client)
    headers = {
        "x-csrf-token": client.cookies.get("ych_csrf"),
        "origin": "http://127.0.0.1:5500",
    }
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    login(client)
    headers = {
        "x-csrf-token": client.cookies.get("ych_csrf"),
        "origin": "https://attacker.example",
    }
    assert client.post("/api/auth/logout", headers=headers).status_code == 403


def test_admin_work_crud_visibility_and_csrf(client):
    login(client)
    assert (
        client.post(
            "/api/admin/works", json={"work_code": "NO", "title": "No CSRF"}
        ).status_code
        == 403
    )
    h = write_headers(client)
    created = client.post(
        "/api/admin/works",
        headers=h,
        json={"work_code": "C1", "title": "New", "is_published": False},
    )
    assert created.status_code == 201
    work_id = created.json()["id"]
    assert client.get(f"/api/works/{work_id}").status_code == 404
    patched = client.patch(
        f"/api/admin/works/{work_id}", headers=h, json={"title": "Updated"}
    )
    assert patched.status_code == 200 and patched.json()["title"] == "Updated"
    updated = client.put(
        f"/api/admin/works/{work_id}",
        headers=h,
        json={"work_code": "C1", "title": "Replaced", "is_published": True},
    )
    assert updated.status_code == 200
    assert client.get(f"/api/works/{work_id}").status_code == 200
    assert (
        client.patch(
            f"/api/admin/works/{work_id}/visibility?is_published=false", headers=h
        ).status_code
        == 200
    )
    assert client.get(f"/api/works/{work_id}").status_code == 404
    assert client.request(
        "DELETE",
        f"/api/admin/works/{work_id}",
        headers=h,
        json={"current_password": ADMIN_PASSWORD},
    ).status_code == 204


def test_admin_delete_work_requires_current_password_and_cascades_only_target(client):
    from app.models import WorkReview

    login(client)
    h = write_headers(client)
    with SessionLocal() as db:
        target = Work(
            work_code="DEL1", title="Delete target", is_published=False,
            public_data={}, preferences={}, internal_data={},
        )
        other = Work(
            work_code="KEEP1", title="Keep target", is_published=False,
            public_data={}, preferences={}, internal_data={},
        )
        db.add_all([target, other])
        db.flush()
        target_id, other_id = target.id, other.id
        db.add_all([
            WorkProgress(work_id=target_id, name="Target progress"),
            WorkProgress(work_id=other_id, name="Keep progress"),
            WorkReview(work_id=target_id, submitted_by_name="staff", status="returned"),
        ])
        db.commit()

    wrong = client.request(
        "DELETE",
        f"/api/admin/works/{target_id}", headers=h,
        json={"current_password": "wrong-password"},
    )
    assert wrong.status_code == 403
    with SessionLocal() as db:
        assert db.get(Work, target_id) is not None
        assert db.query(WorkProgress).filter_by(work_id=target_id).count() == 1
        assert db.query(WorkReview).filter_by(work_id=target_id).count() == 1

    deleted = client.request(
        "DELETE",
        f"/api/admin/works/{target_id}", headers=h,
        json={"current_password": ADMIN_PASSWORD},
    )
    assert deleted.status_code == 204
    with SessionLocal() as db:
        assert db.get(Work, target_id) is None
        assert db.query(WorkProgress).filter_by(work_id=target_id).count() == 0
        assert db.query(WorkReview).filter_by(work_id=target_id).count() == 0
        assert db.get(Work, other_id) is not None
        assert db.query(WorkProgress).filter_by(work_id=other_id).count() == 1


def test_admin_delete_work_rejects_staff_missing_csrf_and_missing_work(client):
    payload = {"current_password": STAFF_PASSWORD}
    login(client, username="staff", password=STAFF_PASSWORD)
    assert client.request(
        "DELETE",
        "/api/admin/works/1", headers=write_headers(client), json=payload
    ).status_code == 403
    client.post("/api/auth/logout", headers=write_headers(client))

    login(client)
    assert client.request(
        "DELETE",
        "/api/admin/works/1", headers={"origin": ORIGIN}, json=payload
    ).status_code == 403
    h = write_headers(client)
    assert client.request(
        "DELETE",
        "/api/admin/works/9999", headers=h,
        json={"current_password": ADMIN_PASSWORD},
    ).status_code == 404
    client.post("/api/auth/logout", headers=h)
    assert client.request(
        "DELETE",
        "/api/admin/works/1", json={"current_password": ADMIN_PASSWORD}
    ).status_code == 401


def test_admin_progress_crud_and_staff_permissions(client):
    login(client)
    h = write_headers(client)
    created = client.patch(
        "/api/admin/works/1/progress",
        headers=h,
        json={"name": "Permit", "content": "submitted", "is_public": False},
    )
    assert created.status_code == 201
    progress_id = created.json()["id"]
    assert client.get("/api/works/1/progress").json() == [
        {
            "id": 1,
            "name": "Design",
            "content": "public update",
            "progress_date": None,
            "is_public": True,
        }
    ]
    assert len(client.get("/api/admin/works/1/progress").json()) == 3
    assert (
        client.patch(
            f"/api/admin/progress/{progress_id}",
            headers=h,
            json={"name": "Approved", "is_public": True},
        ).status_code
        == 200
    )
    assert len(client.get("/api/works/1/progress").json()) == 2
    assert (
        client.delete(f"/api/admin/progress/{progress_id}", headers=h).status_code
        == 204
    )
    client.post("/api/auth/logout", headers=write_headers(client))
    login(client, "staff", STAFF_PASSWORD)
    assert client.get("/api/staff/works/1/progress").status_code == 200
    assert (
        client.patch(
            "/api/admin/works/1/progress",
            headers=write_headers(client),
            json={"name": "X"},
        ).status_code
        == 403
    )


def test_admin_user_management_and_password_change(client):
    login(client)
    h = write_headers(client)
    response = client.post(
        "/api/admin/users",
        headers=h,
        json={
            "username": "newstaff",
            "email": "new@test.local",
            "password": "new-password-123",
            "role": "staff",
        },
    )
    assert response.status_code == 201 and "password_hash" not in response.json()
    uid = response.json()["id"]
    assert (
        client.patch(
            f"/api/admin/users/{uid}", headers=h, json={"is_active": False}
        ).status_code
        == 200
    )
    db = SessionLocal()
    user = db.get(User, uid)
    assert user.password_hash != "new-password-123"
    db.close()
    assert client.delete(f"/api/admin/users/{uid}", headers=h).status_code == 204
    assert (
        client.post(
            "/api/auth/change-password",
            headers=h,
            json={
                "current_password": ADMIN_PASSWORD,
                "new_password": "changed-password-456",
            },
        ).status_code
        == 200
    )


def test_last_active_admin_is_protected_and_admin_can_manage_staff(client):
    login(client)
    h = write_headers(client)
    assert client.patch(
        "/api/admin/users/1", headers=h, json={"role": "staff"}
    ).status_code == 400
    assert client.patch(
        "/api/admin/users/1", headers=h, json={"is_active": False}
    ).status_code == 400
    assert client.delete("/api/admin/users/1", headers=h).status_code == 400

    staff = client.post(
        "/api/admin/users", headers=h,
        json={"username": "guardstaff", "email": "guard@test.local", "password": "guard-password-123", "role": "staff"},
    )
    assert staff.status_code == 201
    admin = client.post(
        "/api/admin/users", headers=h,
        json={"username": "secondadmin", "email": "second-admin@test.local", "password": "guard-password-456", "role": "admin"},
    )
    assert admin.status_code == 201
    second_id = admin.json()["id"]
    assert client.patch(
        f"/api/admin/users/{second_id}", headers=h, json={"role": "staff"}
    ).status_code == 200

    admin2 = client.post(
        "/api/admin/users", headers=h,
        json={"username": "thirdadmin", "email": "third-admin@test.local", "password": "guard-password-789", "role": "admin"},
    )
    assert admin2.status_code == 201
    third_id = admin2.json()["id"]
    assert client.delete(f"/api/admin/users/{third_id}", headers=h).status_code == 204
    admin2 = client.post(
        "/api/admin/users", headers=h,
        json={"username": "thirdadmin", "email": "third-admin@test.local", "password": "guard-password-789", "role": "admin"},
    )
    third_id = admin2.json()["id"]
    assert client.patch(
        f"/api/admin/users/{third_id}", headers=h, json={"is_active": False}
    ).status_code == 200
    assert client.delete(f"/api/admin/users/{third_id}", headers=h).status_code == 204
    assert client.patch(
        f"/api/admin/users/{staff.json()['id']}", headers=h, json={"is_active": False}
    ).status_code == 200


def test_create_admin_cli_allows_only_first_active_admin_and_rolls_back_invalid():
    from scripts.create_admin import create_first_admin
    from app.security import verify_password

    db = SessionLocal()
    try:
        db.query(User).delete()
        db.commit()
        with pytest.raises(ValueError, match="12 to 128"):
            create_first_admin(db, "firstadmin", "first@test.local", "short")
        assert db.query(User).count() == 0
        create_first_admin(db, "firstadmin", "first@test.local", "first-admin-password")
        created = db.query(User).filter_by(username="firstadmin").one()
        assert created.role == "admin" and verify_password("first-admin-password", created.password_hash)
        with pytest.raises(ValueError, match="active administrator already exists"):
            create_first_admin(db, "secondadmin", "second@test.local", "second-admin-password")
        assert db.query(User).count() == 1
    finally:
        db.close()


def test_all_admin_routes_reject_anonymous_requests(client):
    checks = [
        ("GET", "/api/admin/works", None),
        ("POST", "/api/admin/works", {"work_code": "Z", "title": "Z"}),
        ("PUT", "/api/admin/works/1", {"work_code": "A1", "title": "X"}),
        ("PATCH", "/api/admin/works/1", {"title": "X"}),
        ("DELETE", "/api/admin/works/1", {"current_password": ADMIN_PASSWORD}),
        ("PATCH", "/api/admin/works/1/visibility?is_published=false", None),
        ("GET", "/api/admin/works/1/progress", None),
        ("PATCH", "/api/admin/works/1/progress", {"name": "X"}),
        ("PATCH", "/api/admin/progress/1", {"name": "X"}),
        ("DELETE", "/api/admin/progress/1", None),
        ("GET", "/api/admin/users", None),
        (
            "POST",
            "/api/admin/users",
            {
                "username": "xuser",
                "email": "x@test.local",
                "password": "long-password-123",
                "role": "staff",
            },
        ),
        ("PATCH", "/api/admin/users/1", {"is_active": False}),
        ("DELETE", "/api/admin/users/1", None),
        ("POST", "/api/works", {"work_code": "ALIAS", "title": "alias"}),
        ("PUT", "/api/works/1", {"work_code": "A1", "title": "alias"}),
        ("PATCH", "/api/works/1", {"title": "alias"}),
        ("DELETE", "/api/works/1", None),
    ]
    for method, path, body in checks:
        response = client.request(method, path, json=body)
        assert response.status_code == 401, (
            method,
            path,
            response.status_code,
            response.text,
        )
    # Registration is intentionally not exposed; there is no public self-registration API.
    assert (
        client.post(
            "/api/auth/register",
            json={
                "username": "user",
                "email": "u@test.local",
                "password": "long-password-123",
            },
        ).status_code
        == 404
    )


def _seed_five_record_demo():
    """Load the user-supplied raw fixture into the disposable pytest database."""
    project_root = Path(__file__).resolve().parents[2]
    records = json.loads(
        (project_root / "data/demo_p001_p005.json").read_text(encoding="utf-8")
    )["作品"]
    images = json.loads(
        (project_root / "data/demo_p001_p005_images.json").read_text(encoding="utf-8")
    )
    visibility = json.loads(
        (project_root / "data/demo_p001_p010_internal.json").read_text(encoding="utf-8")
    )
    db = SessionLocal()
    works = []
    for record in records:
        info = record["作品基本資料"]
        code = record["作品編號"]
        works.append(
            Work(
                work_code=code,
                title=info["對外作品名稱"],
                city=info["縣市"],
                town=info["鄉鎮市區"],
                work_type=info["建築類型／用途"],
                completion_year=info["委託年份（西元）"],
                area=info["基地面積（㎡）"],
                floors=info["地上樓層數"],
                bedrooms=info["臥室數"],
                structure=info["構造類型"],
                latitude=info["緯度"],
                longitude=info["經度"],
                map_url=info["地圖網址"],
                detail_url=info["作品介紹網址"],
                image_url=images[code]["image_url"],
                is_published=visibility[code]["既有公開"],
                public_data=info,
                preferences=record["住宅需求補填"],
                internal_data={**visibility[code], "時程機能": record["時程機能"]},
                confirmation_status=record["資料確認狀態"],
            )
        )
    db.add_all(works)
    db.commit()
    db.close()


def test_p001_p005_fixture_preserves_source_unknowns_and_real_image_urls(client):
    _seed_five_record_demo()
    project_root = Path(__file__).resolve().parents[2]
    source_records = json.loads(
        (project_root / "data/demo_p001_p005.json").read_text(encoding="utf-8")
    )["作品"]
    assert all("image_url" not in record["作品基本資料"] for record in source_records)
    assert source_records[1]["住宅需求補填"]["空間使用：庭院"] == "無"
    assert source_records[4]["住宅需求補填"]["空間使用：庭院"] == "未記錄"
    rows = client.get("/api/works").json()
    p_rows = [row for row in rows if row["work_code"].startswith("P")]
    assert [row["work_code"] for row in p_rows] == [
        "P001",
        "P002",
        "P003",
        "P004",
        "P005",
    ]
    assert all(row["image_url"].endswith(f"/{row['work_code']}.webp") for row in p_rows)
    p005 = client.get("/api/works/code/P005").json()
    assert p005["public_data"]["作品介紹網址"].endswith("/P005.html")
    db = SessionLocal()
    p005_work = db.query(Work).filter_by(work_code="P005").one()
    assert p005_work.preferences["空間使用：庭院"] == "未記錄"
    assert p005_work.internal_data["時程機能"]["無障礙"] == "未記錄"
    db.close()


def test_p001_p005_recommendation_uses_original_python_filters_and_weights(client):
    _seed_five_record_demo()
    response = client.post(
        "/api/matching/recommend",
        json={
            "town": "宜蘭市",
            "kind": "農舍",
            "area_band": 1,
            "floors": 3,
            "style": "極簡",
            "member": "親子家庭",
            "qualities": ["採光", "通風", "景觀視野", "隱私", "室內外連結"],
            # Original recommend() scores qualities but does not hard-filter spaces.
            "spaces": ["神明廳"],
        },
    )
    assert response.status_code == 200
    ranked = response.json()
    assert [row["work"]["work_code"] for row in ranked] == ["P003", "P001", "P004"]
    assert [row["score"] for row in ranked] == [18, 15, 15]
    assert (
        client.post(
            "/api/matching/recommend",
            json={"town": "頭城鎮", "kind": "連棟透天", "spaces": ["庭院"]},
        ).json()[0]["work"]["work_code"]
        == "P005"
    )


def test_p001_p005_design_candidates_match_original_area_and_floor_filters(client):
    _seed_five_record_demo()
    login(client, "staff", STAFF_PASSWORD)
    rows = client.get("/api/matching/design-candidates?area_band=1&floors=3").json()
    assert [row["work_code"] for row in rows] == ["P003", "P005"]


def test_p001_p005_staff_search_compare_and_admin_visibility_crud(client):
    _seed_five_record_demo()
    login(client, "staff", STAFF_PASSWORD)
    search = client.get("/api/staff/works?q=梅洲").json()
    assert [row["work_code"] for row in search] == ["P003", "P004"]
    assert search[0]["preferences"]["空間使用：庭院"] == "有"
    p_rows = client.get("/api/staff/works").json()
    p_by_code = {row["work_code"]: row for row in p_rows}
    compared = client.post(
        "/api/staff/compare",
        json={"work_ids": [p_by_code["P001"]["id"], p_by_code["P002"]["id"]]},
    ).json()
    assert [row["work_code"] for row in compared] == ["P001", "P002"]
    client.post("/api/auth/logout", headers=write_headers(client))

    login(client, "admin")
    headers = write_headers(client)
    admin_rows = client.get("/api/admin/works").json()
    p001 = next(row for row in admin_rows if row["work_code"] == "P001")
    visibility = client.patch(
        f"/api/admin/works/{p001['id']}/visibility?is_published=false", headers=headers
    )
    assert visibility.status_code == 200
    assert client.get("/api/works/code/P001").status_code == 404
    assert any(
        row["work_code"] == "P001" for row in client.get("/api/staff/works").json()
    )
    assert (
        client.patch(
            f"/api/admin/works/{p001['id']}/visibility?is_published=true",
            headers=headers,
        ).status_code
        == 200
    )

    created = client.post(
        "/api/admin/works",
        headers=headers,
        json={"work_code": "P-DEMO-CRUD", "title": "Demo CRUD", "is_published": False},
    )
    assert created.status_code == 201
    demo_id = created.json()["id"]
    assert (
        client.patch(
            f"/api/admin/works/{demo_id}",
            headers=headers,
            json={"title": "Demo CRUD updated"},
        ).json()["title"]
        == "Demo CRUD updated"
    )
    assert (
        client.request(
            "DELETE", f"/api/admin/works/{demo_id}", headers=headers,
            json={"current_password": ADMIN_PASSWORD},
        ).status_code == 204
    )
