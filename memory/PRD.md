# Celesta Glow E-commerce — PRD

## Original Problem Statement
> https://github.com/shadnazar/ecom.git, clone this — visit prelaunch.celestaglow.com
> Then: bug fixes & feature requests (gift cards, checkout fixes, taxonomy reset, bulk product import, infinite scroll).

## Phase 1 (May 26, 2026) — COMPLETED

### Done
1. **Repo cloned & running**: backend + frontend both UP via supervisor; `.git/.emergent` preserved; protected `.env` vars intact.
2. **Taxonomy V2 applied & locked**:
   - 13 logical Skincare Concerns (Acne, Pigmentation, Dryness, Oily-Pores, Anti-Aging, Sensitive, Texture, Brightening, Under-Eye, Barrier, Skin-Conditions, Sun-Protection, Mens-Skincare).
   - 51 categories (Skincare 16 + Cosmetics 35) with proper parent-child structure: Face / Lips / Eyes / Nails / Tools & Brushes / Makeup Kits.
   - Sentinel `taxonomy_v2_applied=true` in `site_settings` prevents legacy seed from re-inserting old concerns/categories on backend restart.
   - Re-activation guard in `concerns_seed.run_concerns_seed()` undoes any accidental deactivation by legacy `deactivate_legacy_cosmetics_dupes`.
3. **Bulk import**: 7835 products imported from `ULTRA_GRANULAR_MASTER_LIST.xlsx`, then reclassified into Taxonomy V2 (e.g., 1003 lipsticks, 942 moisturizers, 765 nail polishes, etc.). Active products now: ~7862.
4. **Gift cards (admin + checkout)**:
   - Admin page `/admin/gift-cards` is wired: create/edit/delete/history.
   - Code logic: anonymous code, rolling balance, unlimited redemption until ₹0, idempotent per order_id.
   - Cart page (`/cart`) has gift-card input + applied chip + "X left on card" hint.
   - Checkout page summary now shows gift card discount + remaining balance.
   - Seeded `WELCOME500` (₹500) and `VIP1000` (₹1000) for testing.
5. **Checkout charges cleaned up** (per spec):
   - Removed hard-coded "₹50 COD Taxes & Charges" — now reads `cartData.tax_charges / packaging_fee / delivery_fee` directly.
   - Removed COD "4-5 days" extra-charge messaging (cart already handles delivery timing).
   - "Platform fee" merged into "Eco-Friendly Packaging" line (₹15: ₹10 eco + ₹5 platform).
6. **Concern / Category pages**:
   - Show **total product count** (e.g., "1003 items").
   - `ConcernInfiniteSentinel` (IntersectionObserver, 600 px rootMargin) loads next page on scroll + Load More button fallback.
   - Fix: defined the missing `ConcernInfiniteSentinel` React component.

### Backend endpoints active
- `POST /api/admin/gift-cards` / GET / PUT / DELETE / `/history`
- `POST /api/gift-cards/validate`
- `POST /api/admin/products/{slug}/fill-with-ai`  ← Claude haiku 4.5
- `POST /api/admin/products/analyze-url`           ← LLM-extracted product fields
- `PUT /api/admin/products/{slug}` (price-guarded: requires `allow_price_change=true` to mutate price)
- `POST /api/admin/taxonomy/reset-and-reclassify`
- `GET /api/categories?niche=skincare|cosmetics` (now supports niche filter)

## Architecture
- Backend: FastAPI (Python 3.11) + MongoDB; routes under `/api`
- Frontend: React 19 + craco + Tailwind 3 + react-router v7
- Integrations active: Razorpay (test), Emergent LLM (Claude haiku 4.5)

## Known notes
- Cloudinary not configured — image uploads fail until keys set
- WhatsApp credentials not configured
- New imported products have placeholder images (sparkle icon) until Cloudinary or manual upload is done

## Phase 2 (May 26, 2026) — COMPLETED

### Done
1. **Cosmetics homepage redesigned**:
   - New `CosmeticsCategoryHub` component (`/app/frontend/src/components/CosmeticsCategoryHub.js`) surfaces all 6 parent categories (Face / Lips / Eyes / Nails / Tools & Brushes / Makeup Kits) as themed bands, each with brand accent gradient + hero copy ("Cover, conceal, glow.", "Bold, balmy, utterly you.", "Define every flutter.", "Tip-to-toe colour.", etc.).
   - Each band shows its subcategories as horizontal scroll tiles with **live product counts** fetched via `/api/products?category={slug}&limit=1` (cached 120s).
   - Replaces the generic `CircularCategoryStrip` on `/cosmetics`. Legacy `CategoryShowcase` kept gated behind `niche.show_category_showcase=true` for opt-in.
2. **Shade-variant auto-grouping** (`/app/backend/services/shade_grouper.py`):
   - Scans all shade-bearing categories (lipstick, liquid-lipstick, lip-crayon, lip-gloss, lip-liner, lip-tint, kajal, eyeliner, eye-shadow, eye-brow, blush, highlighter, foundation, concealer, compact, contour, bronzer, loose-powder, nail-polish).
   - Buckets products by `(brand_lower, name_prefix_stripped_of_shade_tokens)` — strips trailing palette words (RED/PINK/NUDE/BROWN/etc.), pure-numerics (`008`), SKU codes (`asn08`, `mtmn004`).
   - Bucket of ≥2 → first product becomes the parent; the rest are converted into entries in `parent.shades` (id, name, hex, sku, stock_qty, image) and then deactivated with `shade_parent_slug` link (audit trail, not hard-deleted).
   - Curated palette → hex lookup for ~40 common shade words.
   - **Idempotent**: products with `shade_parent_slug` are skipped on re-run.
   - Initial run absorbed **1172 children into 290 parents** (active product count: 7862 → 6690).
   - Verified on product page: shade picker shows N swatches with "N of N in stock".

### Phase 2 Sample Numbers
- Lipstick: 1003 → 742 (261 absorbed)
- Largest groups: F52 Nailpolish (64 shades), Cb Vegan Nail Lacquer (54), Colorbar Vegan Nail Lacquer (50), Cb Bolly Light Nail Lacquer (38), Elle 18 Nail Pops (27)

## Phase 3 (Backlog / Next)
- **P1**: Wire AdminProducts UI to call `/admin/products/{slug}/fill-with-ai` + `/admin/products/analyze-url` endpoints per-product
- **P2**: Bulk-fetch a representative image per product/category (Unsplash/Pexels API or Gemini image gen) — currently 6690 products use placeholder sparkle icons
- **P2**: Manual review of absorbed shade groups in admin — some palette tokens may have been over-stripped (e.g., shades named after Indian cities like "Banglore", "Mumbai" got recognized correctly but some city names exist as shade names elsewhere)
- **P3**: AI-powered selfie skin analysis (Gemini Nano Banana vision → recommends 3 products → personalized ₹100 gift card)

## Test credentials
See `/app/memory/test_credentials.md`.
