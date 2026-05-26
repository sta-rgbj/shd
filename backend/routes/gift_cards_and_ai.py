"""Gift card admin + checkout APIs + AI-powered product enrichment endpoints.

Endpoints:
  Admin:
    GET    /api/admin/gift-cards
    POST   /api/admin/gift-cards            create
    PUT    /api/admin/gift-cards/{code}
    DELETE /api/admin/gift-cards/{code}
    GET    /api/admin/gift-cards/{code}/history
  Public (checkout):
    POST   /api/gift-cards/validate         {code, order_amount} → {valid, discount, ...}

  AI product enrichment (admin):
    POST   /api/admin/products/{slug}/fill-with-ai   re-generates description, benefits, how-to-use, key ingredients (price untouched)
    POST   /api/admin/products/analyze-url           {url} → scraped/enriched dict (admin pastes brand page URL)
    PUT    /api/admin/products/{slug}                update fields (price guard: prepaid_price/cod_price unchanged unless explicitly opted-in)
"""
from __future__ import annotations
from fastapi import APIRouter, Header, HTTPException, Cookie, Body
from pydantic import BaseModel
from typing import Optional, Dict, Any
from datetime import datetime, timezone
import os
import re
import json
import logging
import uuid

router = APIRouter(prefix="/api", tags=["gift-cards-and-product-ai"])
logger = logging.getLogger(__name__)

_db = None
_gift_card_service = None
_verify_admin = None


def setup(db, gift_card_service, verify_admin_fn):
    global _db, _gift_card_service, _verify_admin
    _db = db
    _gift_card_service = gift_card_service
    _verify_admin = verify_admin_fn


def _auth(x_admin_token, admin_session):
    if _verify_admin is None:
        raise HTTPException(status_code=500, detail="auth not wired")
    _verify_admin(x_admin_token=x_admin_token, admin_session=admin_session)


# ============================================================
# ADMIN — Gift Cards CRUD
# ============================================================

class GiftCardCreate(BaseModel):
    code: Optional[str] = None
    initial_balance: float
    label: Optional[str] = ""
    expiry_date: Optional[str] = None


class GiftCardUpdate(BaseModel):
    label: Optional[str] = None
    is_active: Optional[bool] = None
    expiry_date: Optional[str] = None
    remaining_balance: Optional[float] = None


@router.get("/admin/gift-cards")
async def list_gift_cards(
    page: int = 1, limit: int = 50,
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    _auth(x_admin_token, admin_session)
    return await _gift_card_service.list_cards(page=page, limit=limit)


@router.post("/admin/gift-cards")
async def create_gift_card(
    body: GiftCardCreate,
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    _auth(x_admin_token, admin_session)
    try:
        return await _gift_card_service.create_card(body.code, body.initial_balance, body.label or "", body.expiry_date)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/admin/gift-cards/{code}")
async def update_gift_card(
    code: str,
    body: GiftCardUpdate,
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    _auth(x_admin_token, admin_session)
    fields = body.model_dump(exclude_none=True)
    return await _gift_card_service.update(code, **fields)


@router.delete("/admin/gift-cards/{code}")
async def delete_gift_card(
    code: str,
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    _auth(x_admin_token, admin_session)
    ok = await _gift_card_service.delete(code)
    return {"success": ok}


@router.get("/admin/gift-cards/{code}/history")
async def gift_card_history(
    code: str,
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    _auth(x_admin_token, admin_session)
    return {"redemptions": await _gift_card_service.history(code)}


# ============================================================
# PUBLIC — Validate gift card on checkout
# ============================================================

class GiftCardValidateRequest(BaseModel):
    code: str
    order_amount: float


@router.post("/gift-cards/validate")
async def validate_gift_card(body: GiftCardValidateRequest):
    return await _gift_card_service.validate_for_redemption(body.code, body.order_amount)


# ============================================================
# ADMIN — Per-product edit + AI fill + URL analyze
# ============================================================

class ProductFieldsUpdate(BaseModel):
    name: Optional[str] = None
    short_name: Optional[str] = None
    description: Optional[str] = None
    key_ingredients: Optional[str] = None
    ingredients_full: Optional[str] = None
    benefits: Optional[list] = None
    how_to_use: Optional[str] = None
    size: Optional[str] = None
    images: Optional[list] = None
    category: Optional[str] = None
    concerns: Optional[list] = None
    badges: Optional[list] = None
    brand: Optional[str] = None
    tagline: Optional[str] = None
    stock_qty: Optional[int] = None
    is_to_be_launched: Optional[bool] = None
    is_active: Optional[bool] = None
    # PRICE CHANGES — guarded: pass allow_price_change=true to update
    prepaid_price: Optional[float] = None
    cod_price: Optional[float] = None
    mrp: Optional[float] = None
    allow_price_change: bool = False


@router.put("/admin/products/{slug}")
async def admin_update_product(
    slug: str,
    body: ProductFieldsUpdate,
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    """Admin edit — by default does NOT change prices (per user spec).
    Pass allow_price_change=true to update prepaid/cod/MRP.
    """
    _auth(x_admin_token, admin_session)
    upd = body.model_dump(exclude_none=True)
    allow_price = upd.pop("allow_price_change", False)
    if not allow_price:
        for k in ("prepaid_price", "cod_price", "mrp"):
            upd.pop(k, None)
    if not upd:
        raise HTTPException(status_code=400, detail="Nothing to update")
    upd["updated_at"] = datetime.now(timezone.utc).isoformat()
    r = await _db.products.update_one({"slug": slug}, {"$set": upd})
    if r.matched_count == 0:
        raise HTTPException(status_code=404, detail="Product not found")
    prod = await _db.products.find_one({"slug": slug}, {"_id": 0})
    return prod


class FillWithAIRequest(BaseModel):
    fields: Optional[list] = None  # ["description", "benefits", "how_to_use", "key_ingredients", "concerns"]


@router.post("/admin/products/{slug}/fill-with-ai")
async def fill_with_ai(
    slug: str,
    body: Optional[FillWithAIRequest] = None,
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    """Re-generate description / benefits / how-to-use / key ingredients with Claude.
    Price is never touched.
    """
    _auth(x_admin_token, admin_session)
    prod = await _db.products.find_one({"slug": slug}, {"_id": 0})
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")

    api_key = os.environ.get("EMERGENT_LLM_KEY", "")
    if not api_key:
        raise HTTPException(status_code=503, detail="Emergent LLM key not configured")

    from emergentintegrations.llm.chat import LlmChat, UserMessage
    prompt = f"""Product to enrich:
Brand: {prod.get('brand', '')}
Name: {prod.get('name', '')}
Type: {prod.get('subcategory', '')}
Niche: {prod.get('niche', '')}

Return STRICT JSON only (no markdown fences), exactly these keys:
{{
  "description": "120-180 word consumer-facing product description for an Indian beauty store. Mention key benefits and how it suits Indian skin/weather.",
  "key_ingredients": "Comma-separated 3-6 hero ingredients (omit if obviously cosmetic/makeup)",
  "benefits": ["3-5 short benefit phrases, each <=8 words"],
  "how_to_use": "1-2 sentence usage instruction",
  "tagline": "5-8 word punchy product tagline"
}}
Be factual, concise, no medical claims."""

    try:
        chat = LlmChat(
            api_key=api_key,
            session_id=f"fill-{uuid.uuid4().hex[:8]}",
            system_message="You are an expert Indian beauty/skincare cataloging assistant.",
        ).with_model("anthropic", "claude-haiku-4-5-20251001")
        resp = await chat.send_message(UserMessage(text=prompt))
        match = re.search(r"\{[\s\S]*\}", resp or "")
        if not match:
            raise ValueError("No JSON in LLM response")
        data = json.loads(match.group())
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"AI enrichment failed: {e}")

    upd = {
        "description": (data.get("description") or "")[:1800],
        "key_ingredients": (data.get("key_ingredients") or "")[:400],
        "benefits": list(data.get("benefits") or [])[:8],
        "how_to_use": (data.get("how_to_use") or "")[:400],
        "tagline": (data.get("tagline") or "")[:80],
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "ai_enriched_at": datetime.now(timezone.utc).isoformat(),
    }
    await _db.products.update_one({"slug": slug}, {"$set": upd})
    return {"success": True, "updated": upd}


class AnalyzeURLRequest(BaseModel):
    url: str
    slug: Optional[str] = None  # If provided, applies result to that product


@router.post("/admin/products/analyze-url")
async def analyze_url(
    body: AnalyzeURLRequest,
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    """Scrape a brand product URL → extract name, description, ingredients,
    images. Returns structured dict. Optionally apply to an existing product slug.
    """
    _auth(x_admin_token, admin_session)
    api_key = os.environ.get("EMERGENT_LLM_KEY", "")

    # 1. Fetch HTML
    import httpx
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            r = await client.get(body.url, headers={"User-Agent": "Mozilla/5.0 CelestaGlowBot"})
            r.raise_for_status()
            html = r.text
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not fetch URL: {e}")

    # 2. Extract main content
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "iframe"]):
        tag.decompose()
    title = (soup.find("title").get_text(strip=True) if soup.find("title") else "")[:200]
    # OG image
    og_img = ""
    og = soup.find("meta", property="og:image")
    if og and og.get("content"):
        og_img = og["content"]
    # First couple of large product images
    images = []
    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src") or ""
        if not src or src.startswith("data:"):
            continue
        if any(x in src.lower() for x in ["logo", "icon", "sprite", "favicon"]):
            continue
        if src.startswith("//"):
            src = "https:" + src
        elif src.startswith("/"):
            from urllib.parse import urljoin
            src = urljoin(body.url, src)
        images.append(src)
        if len(images) >= 4:
            break
    if og_img and og_img not in images:
        images.insert(0, og_img)
    # Text content (trim)
    text = soup.get_text(separator=" ", strip=True)[:8000]

    if not api_key:
        return {"title": title, "images": images, "raw_text_preview": text[:500]}

    # 3. LLM extraction
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    prompt = f"""URL: {body.url}
Page title: {title}
Page text (truncated):
{text[:4000]}

Extract product details. Return STRICT JSON only:
{{
  "name": "clean product name",
  "brand": "brand name",
  "description": "120-180 word consumer-facing description",
  "key_ingredients": "comma-separated 3-6 hero ingredients",
  "ingredients_full": "full INCI list if found, else ''",
  "benefits": ["3-5 short benefit phrases"],
  "how_to_use": "1-2 sentence usage",
  "size": "size like '50ml' or ''",
  "tagline": "5-8 word tagline"
}}"""
    try:
        chat = LlmChat(api_key=api_key, session_id=f"url-{uuid.uuid4().hex[:8]}",
                      system_message="You extract clean product data from brand pages.").with_model("anthropic", "claude-haiku-4-5-20251001")
        resp = await chat.send_message(UserMessage(text=prompt))
        match = re.search(r"\{[\s\S]*\}", resp or "")
        data = json.loads(match.group()) if match else {}
    except Exception as e:
        logger.warning(f"[analyze-url] LLM extraction failed: {e}")
        data = {}

    result = {
        "name": data.get("name") or title,
        "brand": data.get("brand") or "",
        "description": data.get("description") or "",
        "key_ingredients": data.get("key_ingredients") or "",
        "ingredients_full": data.get("ingredients_full") or "",
        "benefits": data.get("benefits") or [],
        "how_to_use": data.get("how_to_use") or "",
        "size": data.get("size") or "",
        "tagline": data.get("tagline") or "",
        "images": images,
        "source_url": body.url,
    }

    # Optionally apply directly to a product slug
    if body.slug:
        prod = await _db.products.find_one({"slug": body.slug}, {"_id": 0, "slug": 1})
        if prod:
            upd = {k: v for k, v in result.items() if v and k != "source_url"}
            upd["updated_at"] = datetime.now(timezone.utc).isoformat()
            upd["ai_enriched_at"] = datetime.now(timezone.utc).isoformat()
            # Don't touch price
            await _db.products.update_one({"slug": body.slug}, {"$set": upd})
            result["applied_to_slug"] = body.slug

    return result


# ============================================================
# Admin — taxonomy + reclassification trigger
# ============================================================

@router.post("/admin/taxonomy/reset-and-reclassify")
async def reset_and_reclassify(
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    """One-click: wipe concerns + skincare/cosmetics categories, seed new ones,
    then reclassify all 7000+ products by keyword rules. Idempotent."""
    _auth(x_admin_token, admin_session)
    from taxonomy_v2 import reset_taxonomy, reclassify_all_products
    tx = await reset_taxonomy(_db)
    cls = await reclassify_all_products(_db)
    return {"taxonomy": tx, "reclassification": cls}
