"""Dashboard settings: LLM providers, scrape caps, background jobs."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from routes.auth.deps import get_current_admin
from services import llm_router, settings_repo
from services.listings_repo import is_marketplace_url, norm_search_url

router = APIRouter(prefix="/api/settings", tags=["settings"])


class ProviderKeyBody(BaseModel):
    api_key: str = Field(..., min_length=1, max_length=2048)
    extra_json: dict[str, Any] | None = None


class SettingKV(BaseModel):
    key: str
    value: Any


class BackgroundJobBody(BaseModel):
    id: int | None = None
    name: str = ""
    cron_expr: str | None = None
    interval_seconds: int | None = None
    pakwheels_url: str = ""
    olx_url: str = ""
    use_ai: bool = False
    ai_nl_query: str | None = None
    enabled: bool = True
    max_listings: int = Field(50, ge=1, le=500)


@router.get("", dependencies=[Depends(get_current_admin)])
async def get_all_settings():
    keys = [
        "llm.default_provider",
        "llm.fallback_order",
        "llm.default_model",
        "scrape.max_pages",
        "scrape.max_listings",
        "scrape.max_age_hours",
        "llm.vision_model",
        "news.rss_urls",
        "news.relevance_keywords",
        "fuel.source_urls",
        "demanded.price_cap_pkr",
        "demanded.queries",
    ]
    out = {}
    for k in keys:
        out[k] = await settings_repo.get_setting(k)
    creds = await settings_repo.list_provider_credentials()
    jobs = await settings_repo.list_background_jobs()
    return {
        "settings": out,
        "credentials": creds,
        "ai_configured": await llm_router.configured(),
        "background_jobs": jobs,
    }


@router.post("/kv", dependencies=[Depends(get_current_admin)])
async def set_kv(body: SettingKV):
    if body.key.startswith(("llm.", "local.")):
        raise HTTPException(400, detail="AI models are managed by the server.")
    limits = {"scrape.max_pages": 50, "scrape.max_listings": 500, "scrape.max_age_hours": 8760}
    if body.key in limits and (type(body.value) is not int or not 1 <= body.value <= limits[body.key]):
        raise HTTPException(422, detail="Invalid scrape limit.")
    await settings_repo.set_setting(body.key, body.value)
    return {"ok": True}


@router.post("/credentials/{provider}", dependencies=[Depends(get_current_admin)])
async def set_credential(provider: str, body: ProviderKeyBody):
    if provider.lower() != "cloudflare" or not body.api_key.strip():
        raise HTTPException(400, detail="A Cloudflare token is required.")
    try:
        await settings_repo.upsert_provider_credential(
            provider=provider.lower(),
            api_key_plain=body.api_key,
            extra=body.extra_json,
            is_active=True,
        )
    except ValueError as e:
        raise HTTPException(400, detail=str(e)) from e
    return {"ok": True}


@router.delete("/credentials/{provider}", dependencies=[Depends(get_current_admin)])
async def del_credential(provider: str):
    await settings_repo.delete_provider_credential(provider.lower())
    return {"ok": True}


@router.post("/background-jobs", dependencies=[Depends(get_current_admin)])
async def save_job(body: BackgroundJobBody):
    for source, url in (("pakwheels", body.pakwheels_url), ("olx", body.olx_url)):
        if url and not is_marketplace_url(norm_search_url(url), source):
            raise HTTPException(422, detail=f"Invalid {source} search URL.")
    if not (body.pakwheels_url or body.olx_url or (body.use_ai and body.ai_nl_query)):
        raise HTTPException(422, detail="Provide a marketplace URL or an AI search query.")
    jid = await settings_repo.upsert_background_job(body.model_dump())
    return {"ok": True, "id": jid}


@router.delete("/background-jobs/{job_id}", dependencies=[Depends(get_current_admin)])
async def remove_job(job_id: int):
    await settings_repo.delete_background_job(job_id)
    return {"ok": True}


@router.get("/external/{kind}")
async def external_recent(
    kind: str,
    relevant: bool = Query(
        True,
        description="For kind=news: keep headlines that match automotive/mobility keywords (with fallback).",
    ),
    limit: int = Query(30, ge=1, le=150),
):
    if kind == "news" and relevant:
        return {"items": await settings_repo.recent_news_relevant(limit=limit)}
    return {"items": await settings_repo.recent_external_snapshots(kind, limit=limit)}
