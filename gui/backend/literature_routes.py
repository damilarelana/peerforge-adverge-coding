"""FastAPI literature routes for the coding service.

The shared `adverge.literature.web` handlers own upload bounds, validation and
state-root persistence. This module only maps them to HTTP and shares the
service's API-key dependency.
"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, Depends
from fastapi.responses import JSONResponse

from adverge.literature import web as litweb


def _reply(result):
    status, payload = result
    if status == 200:
        return payload
    return JSONResponse(status_code=status, content=payload)


def build_router(auth_dependency) -> APIRouter:
    router = APIRouter(dependencies=[Depends(auth_dependency)])

    @router.get("/api/v3/literature/status")
    async def literature_status():
        return litweb.status()

    @router.get("/api/v3/literature/citations/list")
    async def literature_citations_list():
        return litweb.list_citations()

    @router.post("/api/v3/literature/citations/get")
    async def literature_citations_get(payload: Dict[str, Any] = Body(...)):
        return _reply(litweb.get_citation(str(payload.get("id") or "")))

    @router.post("/api/v3/literature/citations/check")
    async def literature_citations_check(payload: Dict[str, Any] = Body(...)):
        return _reply(litweb.check_citations(payload))

    @router.get("/api/v3/literature/datasets/list")
    async def literature_datasets_list():
        return litweb.list_datasets()

    @router.post("/api/v3/literature/datasets/get")
    async def literature_datasets_get(payload: Dict[str, Any] = Body(...)):
        return _reply(litweb.get_dataset(str(payload.get("id") or "")))

    @router.post("/api/v3/literature/datasets/curate")
    async def literature_datasets_curate(payload: Dict[str, Any] = Body(...)):
        return _reply(litweb.curate_dataset(payload))

    return router
