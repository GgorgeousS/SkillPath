from fastapi import APIRouter, Depends, HTTPException, Query
from psycopg import errors
from pydantic import ValidationError

from ..deps import get_pool, require_role
from ..services import audit, directory_manage as service
from ..services.directory_models import DraftIn, PublishIn

# Редактировать каталог может только контент-менеджер, даже если у пользователя есть права администратора.
manager_only = require_role("content_manager")
router = APIRouter(prefix="/api/manage", dependencies=[Depends(manager_only)])


@router.get("/catalogue")
def catalogue(pool=Depends(get_pool)):
    with pool.connection() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        content = service.catalogue(conn)
        items = service.drafts(conn)
        for draft in items:
            draft["affected"] = service.impacted(content, draft["entity_type"], draft["entity_key"], draft["data"])
        return {"catalogue": content, "base_revision": service.fingerprint(content), "drafts": items}


@router.put("/drafts")
def save_draft(body: DraftIn, user=Depends(manager_only), pool=Depends(get_pool)):
    try:
        with pool.connection() as conn:
            return service.save_draft(conn, body, user["id"])
    except ValidationError as exc:
        raise HTTPException(422, ". ".join(error["msg"] for error in exc.errors())) from exc


@router.delete("/drafts/{draft_id}", status_code=204)
def discard(draft_id: int, revision: int = Query(gt=0), user=Depends(manager_only), pool=Depends(get_pool)):
    with pool.connection() as conn:
        service.lock(conn, user["id"])
        draft = service.draft_by_id(conn, draft_id)
        if draft["revision"] != revision:
            raise HTTPException(409, "Черновик изменился. Откройте его заново.")
        conn.execute("DELETE FROM directory_drafts WHERE id = %s", (draft_id,))
        audit.record(conn, user["id"], "directory.discard", draft["entity_type"], details={"draft_id": draft_id})


@router.post("/drafts/{draft_id}/publish")
def publish(draft_id: int, body: PublishIn, user=Depends(manager_only), pool=Depends(get_pool)):
    try:
        with pool.connection() as conn:
            return service.publish(conn, draft_id, body, user["id"])
    except errors.IntegrityError as exc:
        raise HTTPException(409, "Запись конфликтует с существующими данными. Обновите справочник.") from exc


@router.get("/directions/{direction_id}/versions")
def versions(direction_id: int, before: int = Query(default=2147483647, gt=0), pool=Depends(get_pool)):
    with pool.connection() as conn:
        rows = conn.execute(
            "SELECT version, published_at, published_by FROM direction_versions WHERE direction_id = %s AND version < %s "
            "ORDER BY version DESC LIMIT 30", (direction_id, before),
        ).fetchall()
        return {"items": [dict(version=r[0], published_at=r[1], published_by=r[2]) for r in rows]}


@router.get("/directions/{direction_id}/versions/{version}")
def version_content(direction_id: int, version: int, pool=Depends(get_pool)):
    with pool.connection() as conn:
        row = conn.execute("SELECT content FROM direction_versions WHERE direction_id = %s AND version = %s",
                           (direction_id, version)).fetchone()
        if not row:
            raise HTTPException(404, "Версия не найдена")
        return row[0]
