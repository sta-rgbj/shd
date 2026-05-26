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

## Phase 3 (May 26, 2026) — COMPLETED

### Done
1. **Skincare homepage redesigned with the same parent-band hub** as Cosmetics:
   - `CosmeticsCategoryHub` generalized — now accepts a `virtualGroups` prop so any niche without DB parents (skincare) can still render routine-step bands.
   - Six skincare bands: **Cleanse & Prep** (cleansers, exfoliators, toners-mists) · **Treat** (serums-treatments, essences-ampoules, spot-treatments) · **Moisturize** (moisturizers, face-oils, barrier-care) · **Protect** (sunscreens) · **Targeted Care** (eye-care, lip-care, brightening, anti-aging) · **Masks & Body** (masks-packs, body-skincare).
   - Per-band themed gradient + emoji + headline copy ("Start with a clean canvas.", "Targeted actives.", "All-day hydration.", "Daily SPF shield.", "Eye, lip, concern-specific care.", "Spa-grade rituals.").
   - Live product counts (e.g., Moisturizers 942, Serums 275, Sunscreens 182).
2. **Removed old skincare CategoryShowcase** — opt-in only behind `niche.show_category_showcase=true`. New hub is the primary "shop by category" surface.
3. **Hub position**: Verified the hub renders **below the bestsellers section** on both /cosmetics and /skincare (matches the user's marked-line spec from IMG_2034).
4. **Admin: category image edit with parent preservation**:
   - `CategoryPatch` Pydantic model (partial update).
   - `PUT /admin/categories/{slug}` only writes fields explicitly sent. Image-only PUT no longer clobbers `parent` / `is_parent` / `subs`.
5. **Admin: product-group inline rename**:
   - `PATCH /admin/product-groups/{group_id}` with `{name: 'X'}` (120-char cap, blank → 400, missing → 404).
   - `GroupNameEditor` component in `AdminMasterTools.js` — pencil icon + inline input + Save/Cancel; ESC aborts, Enter saves. Name shown at top of the group products view.
6. **Bulk import dedup on re-upload**:
   - `wipe_first` default flipped `True` → `False` in `/admin/master-import/upload`.
   - Re-uploading the same xlsx returns `imported=0, skipped=9705` (verified live).

### Backend tests — 16/16 passed (100%)
- `/app/backend/tests/test_skincare_hub_jan2026.py`, report `/app/test_reports/iteration_skincare_hub_jan2026.json`.
- Testing agent flagged minor symmetric issue: concerns PUT is still full-replace (captured as Phase 4 P3).

## Phase 4 (Backlog / Next)
- **P1**: Wire AdminProducts per-product "Analyze URL" + "Fill with AI" buttons (endpoints already exist; just need per-product list UI)
- **P2**: Bulk-fetch / AI-generate representative images for 6690 placeholder-image products
- **P2**: Configure Cloudinary keys for admin uploads
- **P3**: Apply partial-update pattern to `PUT /admin/concerns/{slug}` (symmetry)
- **P3**: Admin merge/split tool for shade groups
- **P3**: AI-powered selfie skin analysis (Gemini Nano Banana vision → recommends 3 products → personalized gift card)

## Test credentials
See `/app/memory/test_credentials.md`.
