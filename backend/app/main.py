import base64
import json
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from types import SimpleNamespace

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db, SessionLocal
from .models import User, Work, WorkProgress, WorkReview, RevokedToken
from .schemas import (
    CompareRequest,
    LoginIn,
    MatchRequest,
    PasswordChange,
    ProgressIn,
    ProgressOut,
    PublicCompareRequest,
    Recommendation,
    StaffProgressIn,
    StaffProgressPatch,
    StaffWorkOut,
    UserCreate,
    WorkDeleteIn,
    UserOut,
    UserPatch,
    WorkIn,
    WorkOut,
    WorkPatch,
    WorkReviewDecision,
    WorkReviewOut,
)
from .security import (
    COOKIE,
    current_user,
    hash_password,
    issue_token,
    require_admin,
    require_csrf,
    require_staff,
    verify_password,
)
from .catalog import (
    get_catalog_work_by_code,
    list_catalog_works,
    uses_catalog_schema,
)
from .startup import upgrade_database
from .services import recommendation
from .admin_guard import (
    acquire_admin_account_guard,
    active_admin_count,
    release_admin_account_guard,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_migrate:
        upgrade_database()
    yield


app = FastAPI(
    title="YCH & SY Arch. Works API",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


def public_work(w):
    return WorkOut.model_validate(w)


def staff_work(w):
    return StaffWorkOut.model_validate(w)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/auth/login", response_model=UserOut)
def login(data: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(
        select(User).where(
            or_(User.username == data.username, User.email == data.username)
        )
    )
    if (
        not user
        or not user.is_active
        or not verify_password(data.password, user.password_hash)
    ):
        raise HTTPException(401, "Invalid username or password")
    minutes = settings.access_token_minutes
    token = issue_token(user.id, minutes)
    csrf = secrets.token_urlsafe(32)
    secure = settings.cookie_secure
    same = settings.cookie_samesite
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        secure=secure,
        samesite=same,
        max_age=minutes * 60,
        path="/",
    )
    response.set_cookie(
        "ych_csrf",
        csrf,
        httponly=False,
        secure=secure,
        samesite=same,
        max_age=minutes * 60,
        path="/",
    )
    return user


@app.post("/api/auth/logout")
def logout(request: Request, response: Response, csrf=Depends(require_csrf)):
    token = request.cookies.get(COOKIE)
    if token:
        try:
            payload = token.split(".")[1]
            data = json.loads(
                base64.urlsafe_b64decode(payload + "=" * ((4 - len(payload) % 4) % 4))
            )
            db = SessionLocal()
            db.add(
                RevokedToken(
                    jti=data["jti"],
                    expires_at=datetime.fromtimestamp(data["exp"], timezone.utc),
                )
            )
            db.commit()
            db.close()
        except Exception:
            pass
    response.delete_cookie(COOKIE, path="/")
    response.delete_cookie("ych_csrf", path="/")
    return {"ok": True}


@app.get("/api/auth/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@app.post("/api/auth/change-password")
def change_password(
    data: PasswordChange,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
    csrf=Depends(require_csrf),
):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    user.password_hash = hash_password(data.new_password)
    db.commit()
    return {"ok": True}


@app.get("/api/works", response_model=list[WorkOut])
def list_works(q: str | None = None, db: Session = Depends(get_db)):
    if uses_catalog_schema(db):
        works = list_catalog_works(db)
        if q:
            query = q.casefold()
            works = [
                work
                for work in works
                if query
                in " ".join(
                    (
                        work["title"] or "",
                        work["work_code"],
                        work["town"] or "",
                    )
                ).casefold()
            ]
        return [public_work(work) for work in works]

    stmt = select(Work).where(Work.is_published.is_(True))
    if q:
        stmt = stmt.where(
            or_(
                Work.title.contains(q),
                Work.work_code.contains(q),
                Work.town.contains(q),
            )
        )
    return [public_work(w) for w in db.scalars(stmt.order_by(Work.work_code))]


@app.get("/api/works/search", response_model=list[WorkOut])
def search_works(
    q: str = Query(min_length=1, max_length=100), db: Session = Depends(get_db)
):
    return list_works(q, db)


@app.get("/api/works/code/{work_code}", response_model=WorkOut)
def get_work_by_code(work_code: str, db: Session = Depends(get_db)):
    if uses_catalog_schema(db):
        work = get_catalog_work_by_code(db, work_code)
        if not work:
            raise HTTPException(404, "Work not found")
        return public_work(work)

    w = db.scalar(
        select(Work).where(Work.work_code == work_code, Work.is_published.is_(True))
    )
    if not w:
        raise HTTPException(404, "Work not found")
    return public_work(w)


@app.get("/api/works/{work_id}", response_model=WorkOut)
def get_work(work_id: str, db: Session = Depends(get_db)):
    if uses_catalog_schema(db):
        w = get_catalog_work_by_code(db, work_id)
        if not w:
            raise HTTPException(404, "Work not found")
        return public_work(w)

    try:
        numeric_id = int(work_id)
    except ValueError:
        raise HTTPException(404, "Work not found")
    w = db.get(Work, numeric_id)
    if not w or not w.is_published:
        raise HTTPException(404, "Work not found")
    return public_work(w)


@app.get("/api/staff/works/{work_id}/progress", response_model=list[ProgressOut])
def staff_progress(
    work_id: int, db: Session = Depends(get_db), user: User = Depends(require_staff)
):
    if not db.get(Work, work_id):
        raise HTTPException(404, "Work not found")
    return list(db.scalars(select(WorkProgress).where(WorkProgress.work_id == work_id)))


@app.post(
    "/api/staff/works/{work_id}/progress", response_model=ProgressOut, status_code=201
)
def staff_progress_create(
    work_id: int,
    data: StaffProgressIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
    csrf=Depends(require_csrf),
):
    if not db.get(Work, work_id):
        raise HTTPException(404, "Work not found")
    item = WorkProgress(work_id=work_id, **data.model_dump(), is_public=False)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@app.patch("/api/staff/progress/{progress_id}", response_model=ProgressOut)
def staff_progress_patch(
    progress_id: int,
    data: StaffProgressPatch,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
    csrf=Depends(require_csrf),
):
    item = db.get(WorkProgress, progress_id)
    if not item:
        raise HTTPException(404, "Progress not found")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@app.get("/api/works/{work_id}/progress", response_model=list[ProgressOut])
def public_progress(work_id: int, db: Session = Depends(get_db)):
    w = db.get(Work, work_id)
    if not w or not w.is_published:
        raise HTTPException(404, "Work not found")
    return list(
        db.scalars(
            select(WorkProgress).where(
                WorkProgress.work_id == work_id, WorkProgress.is_public.is_(True)
            )
        )
    )


@app.post("/api/matching/recommend", response_model=list[Recommendation])
def match(data: MatchRequest, db: Session = Depends(get_db)):
    if uses_catalog_schema(db):
        works = [SimpleNamespace(**work) for work in list_catalog_works(db)]
    else:
        works = list(db.scalars(select(Work).where(Work.is_published.is_(True))))
    return recommendation.recommend(works, data)


@app.post("/api/works/compare", response_model=list[WorkOut])
def public_compare(data: PublicCompareRequest, db: Session = Depends(get_db)):
    # Deliberately serialize only the public response schema and reject the whole
    # request if any requested record is missing or unpublished.
    if uses_catalog_schema(db):
        work_ids = [str(work_id) for work_id in data.work_ids]
        if len(set(work_ids)) != len(work_ids):
            raise HTTPException(422, "work_ids must be unique")
        works = list_catalog_works(db)
        by_id = {work["id"]: work for work in works}
        if any(work_id not in by_id for work_id in work_ids):
            raise HTTPException(404, "One or more public works not found")
        return [public_work(by_id[work_id]) for work_id in work_ids]

    try:
        work_ids = [int(work_id) for work_id in data.work_ids]
    except (TypeError, ValueError):
        raise HTTPException(422, "work_ids must be numeric")
    if len(set(work_ids)) != len(work_ids):
        raise HTTPException(422, "work_ids must be unique")
    works = list(
        db.scalars(
            select(Work).where(Work.id.in_(work_ids), Work.is_published.is_(True))
        )
    )
    by_id = {work.id: work for work in works}
    if len(by_id) != len(set(work_ids)):
        raise HTTPException(404, "One or more public works not found")
    return [public_work(by_id[work_id]) for work_id in work_ids]


@app.get("/api/matching/candidates", response_model=list[WorkOut])
def candidates(
    kind: str | None = None, town: str | None = None, db: Session = Depends(get_db)
):
    if uses_catalog_schema(db):
        works = list_catalog_works(db)
        if kind:
            works = [work for work in works if work["work_type"] == kind]
        if town:
            works = [work for work in works if work["town"] == town]
        return [public_work(work) for work in works]

    stmt = select(Work).where(Work.is_published.is_(True))
    if kind:
        stmt = stmt.where(Work.work_type == kind)
    if town:
        stmt = stmt.where(Work.town == town)
    return [public_work(w) for w in db.scalars(stmt)]


@app.get("/api/matching/design-candidates", response_model=list[WorkOut])
def design_candidates(
    area_band: int | None = Query(default=None, ge=1, le=3),
    floors: int | None = Query(default=None, ge=0, le=100),
    kind: str | None = None,
    town: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    if uses_catalog_schema(db):
        works = list_catalog_works(db, include_private=True)
        if kind:
            works = [work for work in works if work["work_type"] == kind]
        if town:
            works = [work for work in works if work["town"] == town]
        if area_band:
            works = [
                work
                for work in works
                if recommendation.area_band(work["area"]) == area_band
            ]
        if floors:
            works = [work for work in works if work["floors"] == floors]
        return [public_work(work) for work in works]

    # The original design_candidates(..., staff) searches all staff-visible cases,
    # including cases hidden from the public portfolio.
    stmt = select(Work)
    if kind:
        stmt = stmt.where(Work.work_type == kind)
    if town:
        stmt = stmt.where(Work.town == town)
    works = list(db.scalars(stmt))
    if area_band:
        works = [w for w in works if recommendation.area_band(w.area) == area_band]
    if floors:
        works = [w for w in works if w.floors == floors]
    return [public_work(w) for w in works]


@app.get("/api/staff/works", response_model=list[StaffWorkOut])
def staff_works(
    q: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    stmt = select(Work)
    if q:
        stmt = stmt.where(
            or_(
                Work.title.contains(q),
                Work.work_code.contains(q),
                Work.town.contains(q),
            )
        )
    return [staff_work(w) for w in db.scalars(stmt)]


@app.get("/api/staff/works/{work_id}", response_model=StaffWorkOut)
def staff_work_detail(
    work_id: int, db: Session = Depends(get_db), user: User = Depends(require_staff)
):
    w = db.get(Work, work_id)
    if not w:
        raise HTTPException(404, "Work not found")
    return staff_work(w)


@app.post("/api/staff/works", response_model=StaffWorkOut, status_code=201)
def staff_create_work(
    data: WorkIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
    csrf=Depends(require_csrf),
):
    # Create the case and its review record together so neither can be orphaned.
    values = data.model_dump(mode="json")
    values["is_published"] = False
    work = Work(**values)
    db.add(work)
    try:
        db.flush()
        db.add(
            WorkReview(
                work_id=work.id,
                submitted_by_id=user.id,
                submitted_by_name=user.username,
                status="pending",
            )
        )
        db.commit()
        db.refresh(work)
        return staff_work(work)
    except Exception:
        db.rollback()
        raise HTTPException(
            409, "Could not submit work for review; work code may already exist"
        )


@app.get("/api/staff/submissions", response_model=list[WorkReviewOut])
def staff_submissions(
    db: Session = Depends(get_db), user: User = Depends(require_staff)
):
    rows = db.execute(
        select(WorkReview, Work)
        .join(Work, Work.id == WorkReview.work_id)
        .where(WorkReview.submitted_by_id == user.id)
        .order_by(WorkReview.created_at.desc())
    ).all()
    return [
        WorkReviewOut(
            id=r.id,
            work_id=w.id,
            work_code=w.work_code,
            title=w.title,
            submitted_by_id=r.submitted_by_id,
            submitted_by=r.submitted_by_name,
            reviewed_by_id=r.reviewed_by_id,
            status=r.status,
            return_reason=r.return_reason,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r, w in rows
    ]


@app.get("/api/staff/submissions/{work_id}", response_model=StaffWorkOut)
def staff_returned_work(
    work_id: int, db: Session = Depends(get_db), user: User = Depends(require_staff)
):
    review = db.scalar(
        select(WorkReview).where(
            WorkReview.work_id == work_id,
            WorkReview.submitted_by_id == user.id,
            WorkReview.status == "returned",
        )
    )
    if not review:
        raise HTTPException(404, "Returned work not found")
    work = db.get(Work, work_id)
    if not work:
        raise HTTPException(404, "Work not found")
    return staff_work(work)


@app.patch("/api/staff/submissions/{work_id}", response_model=StaffWorkOut)
def staff_resubmit_returned_work(
    work_id: int,
    data: WorkPatch,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
    csrf=Depends(require_csrf),
):
    review = db.scalar(
        select(WorkReview).where(
            WorkReview.work_id == work_id,
            WorkReview.submitted_by_id == user.id,
            WorkReview.status == "returned",
        )
    )
    if not review:
        raise HTTPException(404, "Returned work not found")
    work = db.get(Work, work_id)
    if not work:
        raise HTTPException(404, "Work not found")
    values = data.model_dump(exclude_unset=True, mode="json")
    values.pop("is_published", None)
    for key, value in values.items():
        setattr(work, key, value)
    review.status = "pending"
    review.return_reason = None
    review.reviewed_by_id = None
    review.updated_at = datetime.now(timezone.utc)
    work.is_published = False
    db.commit()
    db.refresh(work)
    return staff_work(work)


@app.delete("/api/staff/submissions/{work_id}", status_code=204)
def staff_delete_returned_work(
    work_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
    csrf=Depends(require_csrf),
):
    review = db.scalar(
        select(WorkReview).where(
            WorkReview.work_id == work_id,
            WorkReview.submitted_by_id == user.id,
            WorkReview.status == "returned",
        )
    )
    if not review:
        raise HTTPException(404, "Returned work not found")
    work = db.get(Work, work_id)
    if work:
        db.delete(work)
    db.delete(review)
    db.commit()
    return Response(status_code=204)


@app.get("/api/admin/reviews", response_model=list[WorkReviewOut])
def admin_reviews(
    status: str | None = Query(default=None, pattern="^(pending|approved|returned)$"),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    stmt = select(WorkReview, Work).join(Work, Work.id == WorkReview.work_id)
    if status:
        stmt = stmt.where(WorkReview.status == status)
    rows = db.execute(stmt.order_by(WorkReview.created_at.desc())).all()
    return [
        WorkReviewOut(
            id=r.id,
            work_id=w.id,
            work_code=w.work_code,
            title=w.title,
            submitted_by_id=r.submitted_by_id,
            submitted_by=r.submitted_by_name,
            reviewed_by_id=r.reviewed_by_id,
            status=r.status,
            return_reason=r.return_reason,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r, w in rows
    ]


@app.patch("/api/admin/reviews/{review_id}", response_model=WorkReviewOut)
def admin_review_decision(
    review_id: int,
    data: WorkReviewDecision,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    review = db.get(WorkReview, review_id)
    if not review:
        raise HTTPException(404, "Review not found")
    if review.status != "pending":
        raise HTTPException(409, "Review has already been decided")
    if data.status == "returned" and not (data.return_reason or "").strip():
        raise HTTPException(422, "A return reason is required")
    result = db.execute(
        update(WorkReview)
        .where(WorkReview.id == review_id, WorkReview.status == "pending")
        .values(
            status=data.status,
            return_reason=(data.return_reason or "").strip() or None,
            reviewed_by_id=user.id,
        )
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Review has already been decided")
    db.commit()
    db.refresh(review)
    work = db.get(Work, review.work_id)
    return WorkReviewOut(
        id=review.id,
        work_id=work.id,
        work_code=work.work_code,
        title=work.title,
        submitted_by_id=review.submitted_by_id,
        submitted_by=review.submitted_by_name,
        reviewed_by_id=review.reviewed_by_id,
        status=review.status,
        return_reason=review.return_reason,
        created_at=review.created_at,
        updated_at=review.updated_at,
    )


@app.post("/api/staff/compare")
def compare(
    data: CompareRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    if len(set(data.work_ids)) != len(data.work_ids):
        raise HTTPException(422, "work_ids must be unique")
    works = list(db.scalars(select(Work).where(Work.id.in_(data.work_ids))))
    by_id = {work.id: work for work in works}
    if len(by_id) != len(data.work_ids):
        raise HTTPException(404, "One or more works not found")
    return [staff_work(by_id[work_id]) for work_id in data.work_ids]


@app.get("/api/admin/works", response_model=list[StaffWorkOut])
def admin_works(db: Session = Depends(get_db), user: User = Depends(require_admin)):
    return [staff_work(w) for w in db.scalars(select(Work))]


def create_work(data: WorkIn, db: Session):
    w = Work(**data.model_dump(mode="json"))
    db.add(w)
    db.commit()
    db.refresh(w)
    return w


@app.post("/api/admin/works", response_model=StaffWorkOut, status_code=201)
def admin_create(
    data: WorkIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    try:
        return staff_work(create_work(data, db))
    except Exception:
        db.rollback()
        raise HTTPException(409, "Could not create work; work code may already exist")


@app.post("/api/works", response_model=StaffWorkOut, status_code=201)
def create(
    data: WorkIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    return admin_create(data, db, user, csrf)


@app.put("/api/admin/works/{work_id}", response_model=StaffWorkOut)
def admin_put(
    work_id: int,
    data: WorkIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    w = db.get(Work, work_id)
    if not w:
        raise HTTPException(404, "Work not found")
    for k, v in data.model_dump(mode="json").items():
        setattr(w, k, v)
    db.commit()
    db.refresh(w)
    return staff_work(w)


@app.patch("/api/admin/works/{work_id}", response_model=StaffWorkOut)
def admin_patch(
    work_id: int,
    data: WorkPatch,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    w = db.get(Work, work_id)
    if not w:
        raise HTTPException(404, "Work not found")
    for k, v in data.model_dump(exclude_unset=True, mode="json").items():
        setattr(w, k, v)
    db.commit()
    db.refresh(w)
    return staff_work(w)


@app.put("/api/works/{work_id}", response_model=StaffWorkOut)
def put_alias(
    work_id: int,
    data: WorkIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    return admin_put(work_id, data, db, user, csrf)


@app.patch("/api/works/{work_id}", response_model=StaffWorkOut)
def patch_alias(
    work_id: int,
    data: WorkPatch,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    return admin_patch(work_id, data, db, user, csrf)


@app.delete("/api/admin/works/{work_id}", status_code=204)
def admin_delete(
    work_id: int,
    data: WorkDeleteIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(403, "Current account password is incorrect")
    w = db.get(Work, work_id)
    if not w:
        raise HTTPException(404, "Work not found")
    db.query(WorkReview).filter(WorkReview.work_id == work_id).delete(
        synchronize_session=False
    )
    db.delete(w)
    db.commit()
    return Response(status_code=204)


@app.delete("/api/works/{work_id}", status_code=204)
def delete_alias(
    work_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    return admin_delete(work_id, data, db, user, csrf)


@app.patch("/api/admin/works/{work_id}/visibility", response_model=StaffWorkOut)
def visibility(
    work_id: int,
    is_published: bool,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    w = db.get(Work, work_id)
    if not w:
        raise HTTPException(404, "Work not found")
    w.is_published = is_published
    db.commit()
    db.refresh(w)
    return staff_work(w)


@app.get("/api/admin/works/{work_id}/progress", response_model=list[ProgressOut])
def admin_progress_list(
    work_id: int, db: Session = Depends(get_db), user: User = Depends(require_admin)
):
    if not db.get(Work, work_id):
        raise HTTPException(404, "Work not found")
    return list(db.scalars(select(WorkProgress).where(WorkProgress.work_id == work_id)))


@app.patch("/api/admin/progress/{progress_id}", response_model=ProgressOut)
def admin_progress_update(
    progress_id: int,
    data: ProgressIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    item = db.get(WorkProgress, progress_id)
    if not item:
        raise HTTPException(404, "Progress not found")
    for k, v in data.model_dump().items():
        setattr(item, k, v)
    db.commit()
    db.refresh(item)
    return item


@app.delete("/api/admin/progress/{progress_id}", status_code=204)
def admin_progress_delete(
    progress_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    item = db.get(WorkProgress, progress_id)
    if not item:
        raise HTTPException(404, "Progress not found")
    db.delete(item)
    db.commit()
    return Response(status_code=204)


@app.patch(
    "/api/admin/works/{work_id}/progress", response_model=ProgressOut, status_code=201
)
def progress(
    work_id: int,
    data: ProgressIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    if not db.get(Work, work_id):
        raise HTTPException(404, "Work not found")
    obj = WorkProgress(work_id=work_id, **data.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@app.get("/api/admin/users", response_model=list[UserOut])
def users(db: Session = Depends(get_db), user: User = Depends(require_admin)):
    return list(db.scalars(select(User).order_by(User.id)))


@app.post("/api/admin/users", response_model=UserOut, status_code=201)
def add_user(
    data: UserCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    obj = User(
        username=data.username,
        email=data.email,
        password_hash=hash_password(data.password),
        role=data.role,
    )
    db.add(obj)
    try:
        db.commit()
        db.refresh(obj)
        return obj
    except Exception:
        db.rollback()
        raise HTTPException(409, "Username or email already exists")


@app.patch("/api/admin/users/{user_id}", response_model=UserOut)
def patch_user(
    user_id: int,
    data: UserPatch,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    acquire_admin_account_guard(db)
    try:
        db.refresh(user)
        if user.role != "admin" or not user.is_active:
            raise HTTPException(403, "Admin role required")
        obj = db.get(User, user_id)
        if not obj:
            raise HTTPException(404, "User not found")
        changes = data.model_dump(exclude_unset=True)
        removes_admin = obj.role == "admin" and obj.is_active and (
            changes.get("role") == "staff" or changes.get("is_active") is False
        )
        if removes_admin and active_admin_count(db) <= 1:
            raise HTTPException(400, "Cannot remove or deactivate the last active administrator")
        if obj.id == user.id and data.is_active is False:
            raise HTTPException(400, "Cannot deactivate your own account")
        for k, v in changes.items():
            setattr(obj, k, v)
        db.commit()
        db.refresh(obj)
        return obj
    except Exception:
        db.rollback()
        raise
    finally:
        release_admin_account_guard(db)


@app.delete("/api/admin/users/{user_id}", status_code=204)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    csrf=Depends(require_csrf),
):
    acquire_admin_account_guard(db)
    try:
        db.refresh(user)
        if user.role != "admin" or not user.is_active:
            raise HTTPException(403, "Admin role required")
        obj = db.get(User, user_id)
        if not obj:
            raise HTTPException(404, "User not found")
        if obj.role == "admin" and obj.is_active and active_admin_count(db) <= 1:
            raise HTTPException(400, "Cannot delete the last active administrator")
        if obj.id == user.id:
            raise HTTPException(400, "Cannot delete your own account")
        db.query(WorkReview).filter(
            or_(WorkReview.submitted_by_id == user_id, WorkReview.reviewed_by_id == user_id)
        ).update(
            {WorkReview.submitted_by_id: None, WorkReview.reviewed_by_id: None},
            synchronize_session=False,
        )
        db.delete(obj)
        db.commit()
        return Response(status_code=204)
    except Exception:
        db.rollback()
        raise
    finally:
        release_admin_account_guard(db)
