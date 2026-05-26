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

## Phase 2 (Backlog / Next)
- **P1**: Admin product edit modal — wire the existing backend endpoints (`fill-with-ai`, `analyze-url`, `PUT /admin/products/{slug}`) into the AdminProducts UI per-product. "Analyze URL" on top, "Fill with AI" on bottom, price field locked unless explicitly unlocked.
- **P1**: Cosmetic homepage redesign — restructure to surface the new parent categories (Face / Lips / Eyes / Nails / Tools / Kits) with proper subcategory grid based on the new taxonomy.
- **P2**: Image enrichment — bulk fetch a representative image per category (Unsplash / Pexels) for the 7862 imported products that currently lack images.
- **P2**: Configure Cloudinary keys for admin uploads.
- **P3**: Auto-shade-group lipstick/nail-polish products by name (e.g., all "Red 03", "Pink 05") into one parent product with shade variants.

## Test credentials
See `/app/memory/test_credentials.md`.
