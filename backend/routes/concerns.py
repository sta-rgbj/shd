"""
Public + admin routes for skin concerns and product categories.
- GET /api/concerns                 -> list all active concerns
- GET /api/concerns/{slug}          -> concern + matching products
- GET /api/categories               -> list all active categories
- GET /api/categories/{slug}        -> category + matching products
- POST/PUT/DELETE /api/admin/...    -> admin CRUD
"""
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, timezone

router = APIRouter()
db = None
admin_sessions = {}


def set_db(database):
    global db
    db = database


def set_admin_sessions(sessions):
    global admin_sessions
    admin_sessions = sessions


def verify_admin(x_admin_token):
    if not x_admin_token:
        raise HTTPException(status_code=401, detail="Unauthorized")
    # Accept active session tokens
    if x_admin_token in admin_sessions:
        return
    # Plain-password fallback — must match the *active* admin hash.
    # Env-seed password is rejected once a custom one is saved.
    import hashlib as _h
    from services.admin_auth import get_cached_active_admin_hash
    if _h.sha256(x_admin_token.encode()).hexdigest() == get_cached_active_admin_hash():
        return
    raise HTTPException(status_code=401, detail="Unauthorized")


# ==================== CONCERNS ====================

class ConcernUpsert(BaseModel):
    slug: str
    name: str
    tagline: str = ""
    icon: str = ""
    image: str = ""
    accent_from: str = "#dcfce7"
    accent_to: str = "#bbf7d0"
    accent_text: str = "#14532d"
    description: str = ""
    sort_order: int = 99
    is_active: bool = True
    niche: str = "skincare"  # 'anti-aging' | 'skincare' | 'cosmetics'


@router.get("/concerns")
async def list_concerns():
    """Public: List all active concerns sorted by sort_order"""
    items = await db.concerns.find({"is_active": True}, {"_id": 0}).sort("sort_order", 1).to_list(50)
    return items


@router.get("/niches")
async def list_niches():
    """Public: List all active niches (top-level 3-pill: anti-aging / skincare / cosmetics)"""
    items = await db.niches.find({"is_active": True}, {"_id": 0}).sort("sort_order", 1).to_list(20)
    return items


@router.get("/concerns/{slug}")
async def get_concern_with_products(
    slug: str,
    page: int = 1,
    limit: int = 24,
    search: Optional[str] = None,
    sort: str = "sort_order",
):
    """Public: Get a concern + paginated products that target it.

    Response: { concern, products, total, page, limit, has_next }.
    The legacy shape (concern + products) is preserved; new fields are additive.
    """
    concern = await db.concerns.find_one({"slug": slug, "is_active": True}, {"_id": 0})
    if not concern:
        raise HTTPException(status_code=404, detail="Concern not found")

    query = {"is_active": True, "concerns": slug}
    if search and search.strip():
        import re as _re
        safe = _re.escape(search.strip())
        query["$or"] = [
            {"name":        {"$regex": safe, "$options": "i"}},
            {"description": {"$regex": safe, "$options": "i"}},
            {"brand":       {"$regex": safe, "$options": "i"}},
            {"tags":        {"$regex": safe, "$options": "i"}},
        ]

    sort_spec = {
        "sort_order": [("sort_order", 1), ("name", 1)],
        "price_asc":  [("prepaid_price", 1)],
        "price_desc": [("prepaid_price", -1)],
        "newest":     [("created_at", -1)],
        "popular":    [("total_orders", -1), ("sort_order", 1)],
    }.get((sort or "sort_order").lower(), [("sort_order", 1)])

    page_i  = max(1, page)
    limit_i = min(100, max(1, limit))
    skip_i  = (page_i - 1) * limit_i

    total = await db.products.count_documents(query)
    products = await db.products.find(query, {"_id": 0}).sort(sort_spec).skip(skip_i).limit(limit_i).to_list(length=None)
    return {
        "concern": concern,
        "products": products,
        "total": total,
        "page": page_i,
        "limit": limit_i,
        "has_next": skip_i + len(products) < total,
    }


@router.post("/admin/concerns")
async def create_concern(data: ConcernUpsert, x_admin_token: str = Header(None, alias="X-Admin-Token")):
    verify_admin(x_admin_token)
    existing = await db.concerns.find_one({"slug": data.slug})
    if existing:
        raise HTTPException(status_code=400, detail="Concern slug already exists")
    doc = data.dict()
    now = datetime.now(timezone.utc).isoformat()
    doc["created_at"] = now
    doc["updated_at"] = now
    await db.concerns.insert_one(doc)
    return {"success": True, "slug": data.slug}


@router.put("/admin/concerns/{slug}")
async def update_concern(slug: str, data: ConcernUpsert, x_admin_token: str = Header(None, alias="X-Admin-Token")):
    verify_admin(x_admin_token)
    update = data.dict()
    update["updated_at"] = datetime.now(timezone.utc).isoformat()
    result = await db.concerns.update_one({"slug": slug}, {"$set": update})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Concern not found")
    return {"success": True}


@router.delete("/admin/concerns/{slug}")
async def delete_concern(slug: str, x_admin_token: str = Header(None, alias="X-Admin-Token")):
    verify_admin(x_admin_token)
    result = await db.concerns.delete_one({"slug": slug})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Concern not found")
    return {"success": True}


@router.get("/admin/concerns")
async def admin_list_concerns(x_admin_token: str = Header(None, alias="X-Admin-Token")):
    verify_admin(x_admin_token)
    items = await db.concerns.find({}, {"_id": 0}).sort("sort_order", 1).to_list(100)
    return items


# ==================== CATEGORIES ====================

class CategoryUpsert(BaseModel):
    slug: str
    name: str
    tagline: str = ""
    icon: str = ""
    image: str = ""
    sort_order: int = 99
    is_active: bool = True
    group: str = "skincare"  # 'skincare' or 'cosmetics' (legacy)
    niche: str = "skincare"  # 'anti-aging' | 'skincare' | 'cosmetics'
    # Taxonomy V2 fields — preserved on partial admin updates.
    is_parent: Optional[bool] = None
    parent: Optional[str] = None
    subs: Optional[List[str]] = None


class CategoryPatch(BaseModel):
    """Partial update — only sent fields are written. Used by /admin/categories/{slug}."""
    name: Optional[str] = None
    tagline: Optional[str] = None
    icon: Optional[str] = None
    image: Optional[str] = None
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None
    niche: Optional[str] = None
    is_parent: Optional[bool] = None
    parent: Optional[str] = None
    subs: Optional[List[str]] = None


@router.get("/categories")
async def list_categories(niche: Optional[str] = None):
    """Public: List all active categories. Optional `niche` filter (skincare/cosmetics)."""
    q = {"is_active": True}
    if niche:
        q["niche"] = niche
    items = await db.categories.find(q, {"_id": 0}).sort("sort_order", 1).to_list(length=None)
    return items


@router.get("/categories/{slug}")
async def get_category_with_products(
    slug: str,
    page: int = 1,
    limit: int = 24,
    search: Optional[str] = None,
    sort: str = "sort_order",
):
    """Public: Get a category + paginated products in it."""
    category = await db.categories.find_one({"slug": slug, "is_active": True}, {"_id": 0})
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    query = {"is_active": True, "category": slug}
    if search and search.strip():
        import re as _re
        safe = _re.escape(search.strip())
        query["$or"] = [
            {"name":        {"$regex": safe, "$options": "i"}},
            {"description": {"$regex": safe, "$options": "i"}},
            {"brand":       {"$regex": safe, "$options": "i"}},
            {"tags":        {"$regex": safe, "$options": "i"}},
        ]

    sort_spec = {
        "sort_order": [("sort_order", 1), ("name", 1)],
        "price_asc":  [("prepaid_price", 1)],
        "price_desc": [("prepaid_price", -1)],
        "newest":     [("created_at", -1)],
        "popular":    [("total_orders", -1), ("sort_order", 1)],
    }.get((sort or "sort_order").lower(), [("sort_order", 1)])

    page_i  = max(1, page)
    limit_i = min(100, max(1, limit))
    skip_i  = (page_i - 1) * limit_i

    total = await db.products.count_documents(query)
    products = await db.products.find(query, {"_id": 0}).sort(sort_spec).skip(skip_i).limit(limit_i).to_list(length=None)
    return {
        "category": category,
        "products": products,
        "total": total,
        "page": page_i,
        "limit": limit_i,
        "has_next": skip_i + len(products) < total,
    }


@router.post("/admin/categories")
async def create_category(data: CategoryUpsert, x_admin_token: str = Header(None, alias="X-Admin-Token")):
    verify_admin(x_admin_token)
    existing = await db.categories.find_one({"slug": data.slug})
    if existing:
        raise HTTPException(status_code=400, detail="Category slug already exists")
    doc = data.dict()
    now = datetime.now(timezone.utc).isoformat()
    doc["created_at"] = now
    doc["updated_at"] = now
    await db.categories.insert_one(doc)
    return {"success": True, "slug": data.slug}


@router.put("/admin/categories/{slug}")
async def update_category(slug: str, data: CategoryPatch, x_admin_token: str = Header(None, alias="X-Admin-Token")):
    """Partial update — only fields explicitly sent are written.

    This preserves the taxonomy_v2 parent/sub relationships when admin only
    changes image/icon/name from the category editor.
    """
    verify_admin(x_admin_token)
    update = {k: v for k, v in data.dict().items() if v is not None}
    if not update:
        raise HTTPException(status_code=400, detail="Nothing to update")
    update["updated_at"] = datetime.now(timezone.utc).isoformat()
    result = await db.categories.update_one({"slug": slug}, {"$set": update})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Category not found")
    return {"success": True}


@router.delete("/admin/categories/{slug}")
async def delete_category(slug: str, x_admin_token: str = Header(None, alias="X-Admin-Token")):
    verify_admin(x_admin_token)
    result = await db.categories.delete_one({"slug": slug})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Category not found")
    return {"success": True}


@router.get("/admin/categories")
async def admin_list_categories(x_admin_token: str = Header(None, alias="X-Admin-Token")):
    verify_admin(x_admin_token)
    items = await db.categories.find({}, {"_id": 0}).sort("sort_order", 1).to_list(100)
    return items


# ==================== SUBCATEGORIES ====================
# Subcategories are filter chips inside a category page. Example:
#   parent_category="brow" → ["Best Sellers", "Luxury", "Everyday", "Pro Use"]
#
# Each product carries an optional `subcategory` field. The category detail
# page reads subcategories for the current parent + filters products
# client-side.

class SubcategoryUpsert(BaseModel):
    slug: str
    name: str
    parent_category: str   # slug of the parent category
    niche: Optional[str] = None  # auto-derived from parent if missing
    tagline: str = ""
    icon: str = ""
    image: str = ""
    sort_order: int = 0
    is_active: bool = True
    accent_from: str = "#dcfce7"
    accent_to: str = "#bbf7d0"
    accent_text: str = "#14532d"


@router.get("/subcategories")
async def list_subcategories(
    category: Optional[str] = None,
    niche: Optional[str] = None,
):
    """Public list. Filter by parent category and/or niche. Only active rows."""
    query = {"is_active": True}
    if category:
        query["parent_category"] = category
    if niche:
        query["niche"] = niche
    items = await db.subcategories.find(query, {"_id": 0}).sort("sort_order", 1).to_list(200)
    return items


@router.get("/admin/subcategories")
async def admin_list_subcategories(x_admin_token: str = Header(None, alias="X-Admin-Token")):
    verify_admin(x_admin_token)
    items = await db.subcategories.find({}, {"_id": 0}).sort("sort_order", 1).to_list(500)
    return items


@router.post("/admin/subcategories")
async def create_subcategory(data: SubcategoryUpsert, x_admin_token: str = Header(None, alias="X-Admin-Token")):
    verify_admin(x_admin_token)
    # Reject empty / whitespace-only slug — prevents zombie rows that break
    # PUT/DELETE URL construction (the path becomes /admin/subcategories/).
    if not data.slug or not data.slug.strip():
        raise HTTPException(status_code=400, detail="Slug is required (lowercase, dashes only — e.g. lipstick-matte).")
    if not data.name or not data.name.strip():
        raise HTTPException(status_code=400, detail="Name is required.")
    # Validate parent category exists
    parent = await db.categories.find_one({"slug": data.parent_category}, {"_id": 0, "niche": 1, "group": 1})
    if not parent:
        raise HTTPException(status_code=400, detail="Parent category not found. Pick an existing category as parent.")
    existing = await db.subcategories.find_one({"slug": data.slug})
    if existing:
        raise HTTPException(status_code=400, detail="Subcategory slug already exists")
    doc = data.dict()
    if not doc.get("niche"):
        doc["niche"] = parent.get("niche") or parent.get("group") or "skincare"
    now = datetime.now(timezone.utc).isoformat()
    doc["created_at"] = now
    doc["updated_at"] = now
    await db.subcategories.insert_one(doc)
    return {"success": True, "slug": data.slug}


@router.put("/admin/subcategories/{slug}")
async def update_subcategory(slug: str, data: SubcategoryUpsert, x_admin_token: str = Header(None, alias="X-Admin-Token")):
    verify_admin(x_admin_token)
    update = data.dict()
    update["updated_at"] = datetime.now(timezone.utc).isoformat()
    result = await db.subcategories.update_one({"slug": slug}, {"$set": update})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Subcategory not found")
    return {"success": True}


@router.delete("/admin/subcategories/{slug}")
async def delete_subcategory(slug: str, x_admin_token: str = Header(None, alias="X-Admin-Token")):
    verify_admin(x_admin_token)
    result = await db.subcategories.delete_one({"slug": slug})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Subcategory not found")
    # Also clear `subcategory` field from any products that referenced it
    await db.products.update_many({"subcategory": slug}, {"$set": {"subcategory": ""}})
    return {"success": True}
