/**
 * CosmeticsCategoryHub — Premium parent-then-subcategory grid for /cosmetics.
 *
 * Renders each parent category (Face / Lips / Eyes / Nails / Tools / Kits) as
 * a band with a labelled left rail and a horizontal-scrollable strip of its
 * subcategories. Each subcategory tile shows the icon, name, and live product
 * count. Tap any tile → navigates to /category/{slug}.
 *
 * Counts are fetched via /api/products?category={slug}&page=1&limit=1 which
 * returns a `total` we use without pulling the full catalog.
 */
import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight, ArrowRight } from 'lucide-react';
import { cachedGet } from '../utils/apiCache';

const API = process.env.REACT_APP_BACKEND_URL;

// Parent → emoji + brand accent. Keeps each band visually distinct without
// loading bespoke artwork (we lean into the new product taxonomy v2 directly).
const PARENT_THEME = {
  'face-makeup':   { icon: '✨', from: '#fff1f2', to: '#fecdd3', text: '#9f1239', accent: '#e11d48' },
  'lips':          { icon: '💋', from: '#fdf2f8', to: '#fbcfe8', text: '#831843', accent: '#db2777' },
  'eyes':          { icon: '👁',  from: '#f5f3ff', to: '#ddd6fe', text: '#4c1d95', accent: '#7c3aed' },
  'nails':         { icon: '💅', from: '#fff7ed', to: '#fed7aa', text: '#7c2d12', accent: '#ea580c' },
  'tools-brushes': { icon: '🖌️', from: '#f8fafc', to: '#e2e8f0', text: '#1e293b', accent: '#475569' },
  'makeup-kits':   { icon: '🎁', from: '#ecfdf5', to: '#a7f3d0', text: '#064e3b', accent: '#059669' },
};

const FALLBACK_THEME = { icon: '🛍', from: '#f1f5f9', to: '#cbd5e1', text: '#0f172a', accent: '#0f766e' };

function SubcatTile({ subcat, count, accent, testIdPrefix }) {
  return (
    <Link
      to={`/category/${subcat.slug}`}
      className="group relative flex-shrink-0 w-[140px] sm:w-[170px] snap-start"
      data-testid={`${testIdPrefix}-subcat-${subcat.slug}`}
    >
      <div
        className="relative aspect-[5/6] rounded-2xl overflow-hidden ring-1 ring-stone-200/80 group-hover:ring-stone-300 bg-white transition-all group-hover:shadow-[0_18px_50px_-15px_rgba(0,0,0,0.18)] group-hover:-translate-y-0.5 duration-500"
      >
        {/* Soft gradient backdrop per parent */}
        <div className="absolute inset-0" style={{ background: `linear-gradient(155deg, white 30%, ${accent}10)` }} />
        {/* Floating shape */}
        <div
          className="absolute -right-6 -bottom-6 w-24 h-24 rounded-full opacity-60 blur-2xl"
          style={{ background: accent }}
        />
        {/* Body */}
        <div className="relative h-full flex flex-col justify-end p-3">
          <p className="text-[10px] sm:text-[11px] font-bold tracking-[0.18em] uppercase mb-0.5" style={{ color: accent }}>
            {count != null ? `${count} ${count === 1 ? 'item' : 'items'}` : '\u00a0'}
          </p>
          <p className="text-sm sm:text-[15px] font-black text-stone-900 leading-snug">{subcat.name}</p>
          <div className="mt-2 inline-flex items-center gap-1 text-[10px] font-bold text-stone-500 group-hover:text-stone-900 transition-colors">
            Shop now <ArrowRight size={11} className="transition-transform group-hover:translate-x-0.5" />
          </div>
        </div>
      </div>
    </Link>
  );
}

function ParentBand({ parent, subcats, counts, testIdPrefix }) {
  const theme = PARENT_THEME[parent.slug] || FALLBACK_THEME;
  return (
    <section
      className="relative rounded-3xl overflow-hidden ring-1 ring-stone-200/80"
      style={{ background: `linear-gradient(120deg, ${theme.from}, ${theme.to})` }}
      data-testid={`${testIdPrefix}-band-${parent.slug}`}
    >
      <div className="absolute inset-y-0 -left-12 w-44 opacity-50 blur-3xl" style={{ background: theme.accent }} />
      <div className="relative px-4 sm:px-7 py-6 sm:py-8">
        <div className="flex items-end justify-between gap-3 mb-4 sm:mb-5">
          <div>
            <p className="text-[10px] sm:text-[11px] font-bold tracking-[0.4em] uppercase mb-1" style={{ color: theme.text }}>
              <span className="mr-1.5" aria-hidden="true">{theme.icon}</span> {parent.name}
            </p>
            <h3 className="font-heading text-xl sm:text-3xl font-black leading-tight" style={{ color: theme.text }}>
              {parent.name === 'Face' && <>Cover, conceal, <span className="italic font-light">glow.</span></>}
              {parent.name === 'Lips' && <>Bold, balmy, <span className="italic font-light">utterly you.</span></>}
              {parent.name === 'Eyes' && <>Define every <span className="italic font-light">flutter.</span></>}
              {parent.name === 'Nails' && <>Tip-to-toe <span className="italic font-light">colour.</span></>}
              {parent.name === 'Tools & Brushes' && <>Pro tools for <span className="italic font-light">pro finish.</span></>}
              {parent.name === 'Makeup Kits & Combos' && <>Curated <span className="italic font-light">kits & combos.</span></>}
            </h3>
          </div>
          <Link
            to={`/category/${parent.slug}`}
            className="hidden sm:inline-flex items-center gap-1 text-xs font-bold hover:underline whitespace-nowrap"
            style={{ color: theme.text }}
            data-testid={`${testIdPrefix}-parent-${parent.slug}`}
          >
            View all <ChevronRight size={13} />
          </Link>
        </div>

        {/* Horizontal scroll strip — touch-flick friendly */}
        <div className="flex gap-3 sm:gap-4 overflow-x-auto pb-2 snap-x snap-mandatory scroll-px-3 -mx-1 px-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
          {subcats.length === 0 ? (
            <p className="text-xs italic text-stone-500 py-6">No subcategories yet.</p>
          ) : (
            subcats.map(sc => (
              <SubcatTile
                key={sc.slug}
                subcat={sc}
                count={counts[sc.slug]}
                accent={theme.accent}
                testIdPrefix={testIdPrefix}
              />
            ))
          )}
        </div>

        <Link
          to={`/category/${parent.slug}`}
          className="sm:hidden mt-3 inline-flex items-center gap-1 text-xs font-bold hover:underline"
          style={{ color: theme.text }}
          data-testid={`${testIdPrefix}-parent-mobile-${parent.slug}`}
        >
          View all {parent.name} <ChevronRight size={13} />
        </Link>
      </div>
    </section>
  );
}

export default function CosmeticsCategoryHub({ categories = [], testIdPrefix = 'cosmetics-hub' }) {
  // Group by parent slug
  const { parents, byParent } = useMemo(() => {
    const parents = categories.filter(c => c.is_parent).sort((a, b) => (a.sort_order || 99) - (b.sort_order || 99));
    const byParent = {};
    for (const c of categories) {
      if (!c.is_parent && c.parent) {
        (byParent[c.parent] = byParent[c.parent] || []).push(c);
      }
    }
    for (const k of Object.keys(byParent)) {
      byParent[k].sort((a, b) => (a.sort_order || 99) - (b.sort_order || 99));
    }
    return { parents, byParent };
  }, [categories]);

  // Per-subcategory product counts (lazy, batched)
  const [counts, setCounts] = useState({});
  useEffect(() => {
    if (!categories.length) return;
    let cancelled = false;
    // Pull totals via /api/products?category=slug&page=1&limit=1 (uses cache)
    const slugs = categories.filter(c => !c.is_parent && c.parent).map(c => c.slug);
    Promise.all(
      slugs.map(slug =>
        cachedGet(`${API}/api/products?category=${slug}&page=1&limit=1`, { ttl: 120_000 })
          .then(r => {
            const total = Array.isArray(r.data) ? r.data.length : (r.data?.total ?? (r.data?.items?.length ?? 0));
            return [slug, total];
          })
          .catch(() => [slug, 0])
      )
    ).then(entries => {
      if (cancelled) return;
      setCounts(Object.fromEntries(entries));
    });
    return () => { cancelled = true; };
  }, [categories]);

  if (!parents.length) return null;

  return (
    <section className="max-w-7xl mx-auto px-3 sm:px-6 py-8 sm:py-12" data-testid={testIdPrefix}>
      <div className="text-center mb-6 sm:mb-9 px-3">
        <p className="text-[10px] sm:text-[11px] font-black tracking-[0.45em] uppercase text-rose-600 mb-1.5">Shop the full range</p>
        <h2 className="font-heading text-2xl sm:text-4xl lg:text-5xl font-black text-stone-900 leading-tight">
          Pick a <span className="italic font-light text-rose-700">category.</span>
        </h2>
        <p className="text-xs sm:text-sm text-stone-500 mt-2 max-w-xl mx-auto">
          Face · Lips · Eyes · Nails · Tools · Kits — every subcategory, every shade, in one tap.
        </p>
      </div>

      <div className="space-y-5 sm:space-y-7">
        {parents.map(p => (
          <ParentBand
            key={p.slug}
            parent={p}
            subcats={byParent[p.slug] || []}
            counts={counts}
            testIdPrefix={testIdPrefix}
          />
        ))}
      </div>
    </section>
  );
}
