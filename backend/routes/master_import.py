"""Admin endpoints for the Master List bulk upload + product-group system.

  POST /api/admin/master-import/upload     Upload xlsx, wipe+import in one shot
  GET  /api/admin/product-groups            List groups (with pagination, filters)
  GET  /api/admin/product-groups/{group_id} Products in a group
  POST /api/admin/products/margin-bulk      Apply +/- % margin to a scope
  POST /api/admin/products/wipe-niche       Wipe products in a niche (admin tool)
"""
from __future__ import annotations
from fastapi import APIRouter, UploadFile, File, Header, HTTPException, Cookie, Body, Query
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin", tags=["master-import"])

_db = None
_admin_sessions = None
_verify_admin = None


def setup(db, admin_sessions, verify_admin_fn):
    global _db, _admin_sessions, _verify_admin
    _db = db
    _admin_sessions = admin_sessions
    _verify_admin = verify_admin_fn


def _auth(x_admin_token, admin_session):
    if _verify_admin is None:
        raise HTTPException(status_code=500, detail="auth not wired")
    _verify_admin(x_admin_token=x_admin_token, admin_session=admin_session)


@router.post("/master-import/upload")
async def master_import_upload(
    file: UploadFile = File(...),
    wipe_first: bool = Query(False, description="If true, deletes existing cosmetics+skincare products before import. Default false — dedup-by-slug prevents duplicates on re-upload."),
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    """Upload the ULTRA_GRANULAR_MASTER_LIST.xlsx and import.

    DEDUP CONTRACT: re-uploading the same file is safe — products are uniquely
    keyed by `slug` (derived from brand + name). Re-runs return imported=0 if
    nothing new exists.

    Skips LLM enrichment for speed (9k+ rows).
    """
    _auth(x_admin_token, admin_session)
    from services.fast_bulk_import import FastBulkImportService
    if not (file.filename or "").lower().endswith((".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="Only .xlsx / .xls supported")
    content = await file.read()
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 50MB)")
    svc = FastBulkImportService(_db)
    wipe_result = None
    if wipe_first:
        wipe_result = await svc.wipe_niches(["cosmetics", "skincare"])
    try:
        result = await svc.import_from_bytes(content, batch_size=500)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Import failed: {e}")
    return {"success": True, "wipe": wipe_result, "import": result}


@router.get("/product-groups")
async def list_product_groups(
    niche: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    """List product groups with pagination."""
    _auth(x_admin_token, admin_session)
    q = {}
    if niche:
        q["niche"] = niche
    total = await _db.product_groups.count_documents(q)
    cur = _db.product_groups.find(q, {"_id": 0}).sort([("niche", 1), ("group_no", 1)]).skip((page - 1) * limit).limit(limit)
    items = await cur.to_list(limit)
    return {"items": items, "total": total, "page": page, "limit": limit, "has_next": page * limit < total}


@router.get("/product-groups/{group_id}")
async def get_group_products(
    group_id: str,
    page: int = Query(1, ge=1),
    limit: int = Query(80, ge=1, le=200),
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    """Get products in a specific group (paginated)."""
    _auth(x_admin_token, admin_session)
    q = {"product_group_id": group_id}
    total = await _db.products.count_documents(q)
    group = await _db.product_groups.find_one({"group_id": group_id}, {"_id": 0})
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
    cur = _db.products.find(q, {"_id": 0}).sort("product_group_index", 1).skip((page - 1) * limit).limit(limit)
    items = await cur.to_list(limit)
    return {"group": group, "items": items, "total": total, "page": page, "limit": limit, "has_next": page * limit < total}


class GroupRenameRequest(BaseModel):
    name: str


@router.patch("/product-groups/{group_id}")
async def rename_product_group(
    group_id: str,
    body: GroupRenameRequest,
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    """Rename a product group (admin edits the label shown above the 80-product chunk)."""
    _auth(x_admin_token, admin_session)
    name = (body.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Name is required")
    if len(name) > 120:
        raise HTTPException(status_code=400, detail="Name too long (max 120 chars)")
    result = await _db.product_groups.update_one(
        {"group_id": group_id},
        {"$set": {"name": name, "renamed_at": datetime.now(timezone.utc).isoformat()}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Group not found")
    return {"success": True, "group_id": group_id, "name": name}


class MarginBulkRequest(BaseModel):
    delta_percent: float  # +5 means raise price by 5%, -5 means lower by 5%
    scope: str  # "all" | "niche" | "group" | "category"
    niche: Optional[str] = None
    group_id: Optional[str] = None
    category: Optional[str] = None
    apply_to_mrp: bool = False  # If true, MRP also updates; otherwise only listing prices change
    update_dealer: bool = False  # If true, dealer_price also changes (rare)


@router.post("/products/margin-bulk")
async def apply_bulk_margin(
    req: MarginBulkRequest = Body(...),
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    """Apply a +/-% margin shift across a scope.

    Example: scope=group, group_id=grp-cosmetics-001, delta_percent=5
    → raises every product in that group's listing price by 5%.
    """
    _auth(x_admin_token, admin_session)
    q = {}
    if req.scope == "all":
        pass
    elif req.scope == "niche":
        if not req.niche:
            raise HTTPException(status_code=400, detail="niche required")
        q["niche"] = req.niche
    elif req.scope == "group":
        if not req.group_id:
            raise HTTPException(status_code=400, detail="group_id required")
        q["product_group_id"] = req.group_id
    elif req.scope == "category":
        if not req.category:
            raise HTTPException(status_code=400, detail="category required")
        q["category"] = req.category
    else:
        raise HTTPException(status_code=400, detail="Invalid scope")

    factor = 1 + (req.delta_percent / 100.0)
    if factor <= 0:
        raise HTTPException(status_code=400, detail="Resulting factor must be positive")

    affected = 0
    async for prod in _db.products.find(q, {"_id": 0, "slug": 1, "prepaid_price": 1, "cod_price": 1, "mrp": 1, "dealer_price": 1}):
        upd = {}
        new_prepaid = max(1, int(round((prod.get("prepaid_price") or 0) * factor)))
        new_cod = max(1, int(round((prod.get("cod_price") or 0) * factor)))
        upd["prepaid_price"] = new_prepaid
        upd["cod_price"] = new_cod
        if req.apply_to_mrp:
            upd["mrp"] = max(1, int(round((prod.get("mrp") or 0) * factor)))
        if req.update_dealer:
            upd["dealer_price"] = max(0, int(round((prod.get("dealer_price") or 0) * factor)))
        # Recompute discount % if mrp is unchanged
        new_mrp = upd.get("mrp", prod.get("mrp") or 0)
        if new_mrp > 0 and new_prepaid > 0 and new_prepaid < new_mrp:
            upd["discount_percent"] = int(round((new_mrp - new_prepaid) / new_mrp * 100))
        else:
            upd["discount_percent"] = 0
        upd["updated_at"] = datetime.now(timezone.utc).isoformat()
        await _db.products.update_one({"slug": prod["slug"]}, {"$set": upd})
        affected += 1

    return {
        "success": True,
        "affected": affected,
        "scope": req.scope,
        "delta_percent": req.delta_percent,
    }


@router.post("/products/wipe-niche")
async def wipe_niche(
    niches: List[str] = Body(..., embed=True),
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    """Wipe all products + groups in given niches (dangerous; admin tool)."""
    _auth(x_admin_token, admin_session)
    from services.fast_bulk_import import FastBulkImportService
    svc = FastBulkImportService(_db)
    return await svc.wipe_niches(niches)


# ============================================================
# Niche-segmented order download (3 niches × dealer/in-house)
# ============================================================

@router.get("/orders/export-sheet")
async def export_orders(
    niche: str = Query("all", description="anti-aging | skincare | cosmetics | all"),
    sheet_type: str = Query("inhouse", description="inhouse | dealer"),
    status: Optional[str] = Query(None, description="optional status filter"),
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    """Generate HTML invoice/list for download (browser saves as PDF).

    sheet_type=inhouse: full details (name, phone, full address, prices, AWB)
    sheet_type=dealer:  customer name + product name + qty ONLY
    """
    _auth(x_admin_token, admin_session)
    q = {}
    if status:
        q["status"] = status
    # Niche filter: load product slugs from this niche, then filter orders that contain them
    if niche != "all":
        prod_slugs = [p["slug"] async for p in _db.products.find({"niche": niche}, {"_id": 0, "slug": 1})]
        q["items.slug"] = {"$in": prod_slugs}

    orders = await _db.orders.find(q, {"_id": 0}).sort("created_at", -1).to_list(5000)

    # Filter items per niche too (so dealer sheets only contain niche-relevant products)
    if niche != "all":
        slug_set = set(prod_slugs)
        for o in orders:
            if o.get("items"):
                o["items"] = [it for it in o["items"] if (it.get("slug") or it.get("product_slug")) in slug_set]

    title = f"{niche.title()} – {sheet_type.title()} Sheet"
    now = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")

    if sheet_type == "dealer":
        # Minimal columns
        rows_html = []
        for o in orders:
            for it in (o.get("items") or []):
                rows_html.append(
                    f"<tr><td>{o.get('order_id','')}</td>"
                    f"<td>{o.get('name','')}</td>"
                    f"<td>{it.get('name','')}</td>"
                    f"<td style='text-align:center'>{it.get('quantity',1)}</td></tr>"
                )
        headers = ["Order ID", "Customer Name", "Product", "Qty"]
    else:
        # Full details
        rows_html = []
        for o in orders:
            items_str = ", ".join(f"{it.get('name','')} ×{it.get('quantity',1)}" for it in (o.get("items") or []))
            addr = f"{o.get('house_number','')}, {o.get('area','')}, {o.get('state','')} - {o.get('pincode','')}"
            rows_html.append(
                f"<tr><td>{o.get('order_id','')}</td>"
                f"<td>{o.get('name','')}<br/><span style='color:#888;font-size:11px'>+91 {o.get('phone','')}</span></td>"
                f"<td style='font-size:12px'>{addr}</td>"
                f"<td style='font-size:12px'>{items_str}</td>"
                f"<td style='text-align:right'><b>₹{o.get('amount',0)}</b></td>"
                f"<td>{o.get('payment_method','')}</td>"
                f"<td>{o.get('status','')}</td>"
                f"<td style='font-family:monospace;font-size:11px'>{o.get('awb_number','-')}</td></tr>"
            )
        headers = ["Order ID", "Customer", "Address", "Items", "Amount", "Payment", "Status", "AWB"]

    th_html = "".join(f"<th>{h}</th>" for h in headers)
    body_html = "".join(rows_html) or "<tr><td colspan='10' style='text-align:center;padding:30px;color:#888'>No orders found</td></tr>"

    html = f"""<!DOCTYPE html>
<html><head><meta charset='utf-8'>
<title>{title}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 40px; color:#222 }}
  .header {{ display:flex; justify-content:space-between; align-items:end; border-bottom:3px solid #047857; padding-bottom:14px; margin-bottom:24px; }}
  h1 {{ color:#047857; margin:0; font-size:24px; letter-spacing:-0.5px }}
  .meta {{ color:#666; font-size:13px }}
  table {{ width:100%; border-collapse:collapse; font-size:13px }}
  th {{ background:#047857; color:white; padding:10px 12px; text-align:left; font-size:11px; letter-spacing:0.6px; text-transform:uppercase }}
  td {{ padding:10px 12px; border-bottom:1px solid #eee; vertical-align:top }}
  tr:hover td {{ background:#fafafa }}
  .footer {{ margin-top:30px; color:#888; font-size:11px; text-align:center }}
  @media print {{ body {{ margin:20px }} }}
</style></head>
<body>
  <div class='header'>
    <div>
      <h1>Celesta Glow — {title}</h1>
      <div class='meta'>{len(orders)} orders • Generated {now}</div>
    </div>
    <button onclick='window.print()' style='background:#047857;color:white;border:0;padding:10px 18px;border-radius:8px;font-weight:600;cursor:pointer'>Print / Save PDF</button>
  </div>
  <table>
    <thead><tr>{th_html}</tr></thead>
    <tbody>{body_html}</tbody>
  </table>
  <div class='footer'>Celesta Glow Pvt Ltd • Generated on {now}</div>
</body></html>"""

    from fastapi.responses import HTMLResponse
    return HTMLResponse(content=html)


# ============================================================
# Delhivery auto-status sync — fetch latest tracking for all shipped orders
# ============================================================

@router.post("/orders/sync-delhivery")
async def sync_delhivery_status(
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    admin_session: Optional[str] = Cookie(None),
):
    """Pull latest status from Delhivery for every order with an AWB.

    Updates order.status when Delhivery says delivered / in-transit / returned.
    Safe to call repeatedly — it's idempotent.
    """
    _auth(x_admin_token, admin_session)
    from services.delhivery_service import delhivery_service
    if delhivery_service is None or not delhivery_service.api_key:
        return {"success": False, "error": "Delhivery API key not configured", "synced": 0}

    # Only orders with AWB and not yet 'delivered'/'cancelled'
    q = {
        "awb_number": {"$exists": True, "$ne": ""},
        "status": {"$nin": ["delivered", "cancelled"]},
    }
    synced = 0
    updated = 0
    errors = 0
    async for o in _db.orders.find(q, {"_id": 0, "order_id": 1, "awb_number": 1, "status": 1}):
        synced += 1
        try:
            tracking = await delhivery_service.track_shipment(o["awb_number"])
            if not tracking.get("success"):
                continue
            dstat = (tracking.get("status") or "").lower()
            new_status = None
            if "delivered" in dstat:
                new_status = "delivered"
            elif "rto" in dstat or "return" in dstat:
                new_status = "returned"
            elif "out for delivery" in dstat or "in transit" in dstat or "manifested" in dstat or "dispatched" in dstat:
                new_status = "shipped"
            if new_status and new_status != o.get("status"):
                await _db.orders.update_one(
                    {"order_id": o["order_id"]},
                    {"$set": {
                        "status": new_status,
                        "delivery_status": dstat,
                        "delivery_location": tracking.get("status_location", ""),
                        "last_tracking_update": datetime.now(timezone.utc).isoformat(),
                    }},
                )
                updated += 1
        except Exception as e:
            errors += 1
            logger.warning(f"[delhivery-sync] {o['order_id']}: {e}")

    return {"success": True, "synced": synced, "updated": updated, "errors": errors}
