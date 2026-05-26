import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { Upload, Layers, Percent, FileDown, RefreshCw, AlertTriangle, CheckCircle, Truck, Edit2, X, Sparkles, Link as LinkIcon } from 'lucide-react';
import { getAdminToken } from '../../utils/adminAuth';

const API = process.env.REACT_APP_BACKEND_URL + '/api';
const getAdminAuthHeaders = () => ({ 'X-Admin-Token': getAdminToken() || '' });

/**
 * AdminMasterTools — single-page admin panel for:
 *  1. Master List bulk upload (ULTRA_GRANULAR_MASTER_LIST.xlsx)
 *  2. Product Groups viewer + pagination
 *  3. Bulk margin updater (+/- % across scope)
 *  4. Niche-segmented order downloads (dealer / in-house HTML→PDF)
 *  5. Delhivery auto-sync
 */
export default function AdminMasterTools() {
  const [tab, setTab] = useState('upload');
  return (
    <div className="max-w-6xl mx-auto px-4 py-6">
      <h1 className="text-2xl font-black tracking-tight mb-1">Master Tools</h1>
      <p className="text-sm text-gray-500 mb-5">Bulk upload, product groups, margin updater, and order downloads.</p>

      <div className="flex gap-2 mb-6 border-b border-gray-200 overflow-x-auto">
        {[
          { id: 'upload', icon: Upload, label: 'Master Upload' },
          { id: 'groups', icon: Layers, label: 'Product Groups' },
          { id: 'margin', icon: Percent, label: 'Margin Bulk' },
          { id: 'orders', icon: FileDown, label: 'Order Export' },
          { id: 'delhivery', icon: Truck, label: 'Delhivery Sync' },
        ].map(t => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            data-testid={`mt-tab-${t.id}`}
            className={`flex items-center gap-2 px-4 py-3 text-sm font-semibold border-b-2 transition-all whitespace-nowrap ${
              tab === t.id
                ? 'border-emerald-600 text-emerald-700'
                : 'border-transparent text-gray-500 hover:text-gray-700'
            }`}
          >
            <t.icon size={16} /> {t.label}
          </button>
        ))}
      </div>

      {tab === 'upload' && <MasterUploadPanel />}
      {tab === 'groups' && <ProductGroupsPanel />}
      {tab === 'margin' && <MarginBulkPanel />}
      {tab === 'orders' && <OrderExportPanel />}
      {tab === 'delhivery' && <DelhiverySyncPanel />}
    </div>
  );
}

// ============================================================
// 1. Master Upload Panel
// ============================================================
function MasterUploadPanel() {
  const [file, setFile] = useState(null);
  const [wipeFirst, setWipeFirst] = useState(true);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [err, setErr] = useState('');

  const upload = async () => {
    if (!file) return;
    setBusy(true); setErr(''); setResult(null);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const { data } = await axios.post(
        `${API}/admin/master-import/upload?wipe_first=${wipeFirst}`,
        fd,
        { headers: { ...getAdminAuthHeaders(), 'Content-Type': 'multipart/form-data' }, timeout: 300000 }
      );
      setResult(data);
    } catch (e) {
      setErr(e?.response?.data?.detail || e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="bg-white rounded-2xl border border-gray-200 p-6">
      <h2 className="font-bold text-lg mb-2">Upload Master List</h2>
      <p className="text-sm text-gray-500 mb-4">
        Drop your <code className="bg-gray-100 px-1.5 py-0.5 rounded text-xs">ULTRA_GRANULAR_MASTER_LIST.xlsx</code>. Dedupes by (brand + name). Auto-grouped into 80 products per group.
      </p>

      <label className="block">
        <input
          type="file"
          accept=".xlsx,.xls"
          onChange={e => setFile(e.target.files?.[0])}
          data-testid="mt-upload-input"
          className="block w-full text-sm border border-gray-300 rounded-lg p-3 cursor-pointer file:mr-3 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-emerald-50 file:text-emerald-700 file:font-semibold hover:file:bg-emerald-100"
        />
      </label>

      <label className="flex items-center gap-2 mt-4 text-sm">
        <input
          type="checkbox"
          checked={wipeFirst}
          onChange={e => setWipeFirst(e.target.checked)}
          data-testid="mt-wipe-first"
          className="w-4 h-4"
        />
        <span>Wipe existing <b>cosmetics</b> + <b>skincare</b> products first (recommended for clean re-import; anti-aging is preserved)</span>
      </label>

      {wipeFirst && (
        <div className="mt-3 bg-amber-50 border border-amber-200 rounded-lg p-3 flex gap-2 text-xs text-amber-900">
          <AlertTriangle size={16} className="flex-shrink-0 mt-0.5" />
          <span>Existing cosmetics + skincare products will be deleted. Anti-aging products (5) will remain untouched.</span>
        </div>
      )}

      <button
        onClick={upload}
        disabled={!file || busy}
        data-testid="mt-upload-btn"
        className="mt-5 bg-emerald-600 hover:bg-emerald-700 text-white font-bold py-3 px-8 rounded-xl disabled:opacity-50 disabled:cursor-not-allowed inline-flex items-center gap-2"
      >
        {busy ? <RefreshCw className="animate-spin" size={16} /> : <Upload size={16} />}
        {busy ? 'Uploading & importing...' : 'Upload & Import'}
      </button>

      {err && (
        <div className="mt-4 bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-800">
          {err}
        </div>
      )}

      {result && (
        <div className="mt-5 bg-emerald-50 border border-emerald-200 rounded-xl p-4">
          <div className="flex items-center gap-2 font-bold text-emerald-800 mb-2">
            <CheckCircle size={18} /> Import complete
          </div>
          <pre className="text-xs text-emerald-900 whitespace-pre-wrap font-mono">
{JSON.stringify(result, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}

// ============================================================
// 2. Product Groups Panel
// ============================================================
function ProductGroupsPanel() {
  const [niche, setNiche] = useState('cosmetics');
  const [page, setPage] = useState(1);
  const [groups, setGroups] = useState(null);
  const [selected, setSelected] = useState(null);
  const [groupProducts, setGroupProducts] = useState(null);
  const [groupPage, setGroupPage] = useState(1);
  const [editing, setEditing] = useState(null);

  const loadGroups = useCallback(async () => {
    setGroups(null);
    const { data } = await axios.get(`${API}/admin/product-groups?niche=${niche}&page=${page}&limit=50`, {
      headers: getAdminAuthHeaders(),
    });
    setGroups(data);
  }, [niche, page]);

  useEffect(() => { loadGroups(); }, [loadGroups]);

  const openGroup = async (gid, gp = 1) => {
    setSelected(gid);
    setGroupPage(gp);
    setGroupProducts(null);
    const { data } = await axios.get(`${API}/admin/product-groups/${gid}?page=${gp}&limit=80`, {
      headers: getAdminAuthHeaders(),
    });
    setGroupProducts(data);
  };

  return (
    <div className="grid md:grid-cols-3 gap-4">
      <div className="md:col-span-1 bg-white rounded-2xl border border-gray-200 p-4">
        <div className="flex gap-2 mb-3">
          {['cosmetics', 'skincare', 'anti-aging'].map(n => (
            <button
              key={n}
              onClick={() => { setNiche(n); setPage(1); setSelected(null); }}
              data-testid={`mt-niche-${n}`}
              className={`flex-1 text-xs font-bold py-2 rounded-lg ${niche === n ? 'bg-emerald-600 text-white' : 'bg-gray-100 text-gray-700'}`}
            >
              {n}
            </button>
          ))}
        </div>
        <p className="text-xs text-gray-500 mb-2">Groups: {groups?.total || '...'}</p>
        <div className="space-y-1 max-h-[500px] overflow-y-auto">
          {(groups?.items || []).map(g => (
            <button
              key={g.group_id}
              onClick={() => openGroup(g.group_id)}
              data-testid={`mt-group-${g.group_id}`}
              className={`block w-full text-left text-sm px-3 py-2.5 rounded-lg transition ${
                selected === g.group_id ? 'bg-emerald-100 text-emerald-900 font-semibold' : 'hover:bg-gray-50'
              }`}
            >
              <div className="font-semibold">{g.name}</div>
              <div className="text-xs text-gray-500">{g.size} products</div>
            </button>
          ))}
        </div>
      </div>

      <div className="md:col-span-2 bg-white rounded-2xl border border-gray-200 p-4">
        {!selected && <p className="text-sm text-gray-400 text-center py-12">Select a group to view its products.</p>}
        {selected && !groupProducts && <p className="text-sm text-gray-400 text-center py-12">Loading...</p>}
        {selected && groupProducts && (
          <>
            <GroupNameEditor
              group={groupProducts.group}
              total={groupProducts.total}
              onRenamed={(newName) => {
                // optimistically update list + detail
                setGroupProducts(g => g ? { ...g, group: { ...g.group, name: newName } } : g);
                setGroups(s => s ? { ...s, items: (s.items || []).map(it => it.group_id === groupProducts.group.group_id ? { ...it, name: newName } : it) } : s);
              }}
            />
            <table className="w-full text-sm">
              <thead className="text-xs text-gray-500 uppercase border-b">
                <tr>
                  <th className="text-left py-2">Product</th>
                  <th className="text-left py-2">Brand</th>
                  <th className="text-right py-2">Price</th>
                  <th className="text-right py-2">MRP</th>
                  <th className="text-right py-2">Edit</th>
                </tr>
              </thead>
              <tbody>
                {(groupProducts.items || []).map(p => (
                  <tr key={p.slug} className="border-b border-gray-50 hover:bg-gray-50">
                    <td className="py-2 truncate max-w-xs">{p.name}</td>
                    <td className="py-2 text-gray-500">{p.brand}</td>
                    <td className="py-2 text-right font-semibold">₹{p.prepaid_price}</td>
                    <td className="py-2 text-right text-gray-400 line-through">₹{p.mrp}</td>
                    <td className="py-2 text-right">
                      <button onClick={() => setEditing(p)} data-testid={`mt-edit-${p.slug}`} className="text-emerald-600 hover:text-emerald-800 p-1"><Edit2 size={14} /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="flex justify-between items-center mt-3 text-xs">
              <button onClick={() => openGroup(selected, Math.max(1, groupPage - 1))} disabled={groupPage <= 1} className="px-3 py-1 bg-gray-100 rounded disabled:opacity-50">Prev</button>
              <span>Page {groupPage}</span>
              <button onClick={() => openGroup(selected, groupPage + 1)} disabled={!groupProducts?.has_next} className="px-3 py-1 bg-gray-100 rounded disabled:opacity-50">Next</button>
            </div>
          </>
        )}
      </div>

      {editing && <ProductEditModal product={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); openGroup(selected, groupPage); }} />}
    </div>
  );
}

// ============================================================
// Group Name Editor — shown at the top of the group products view
// Lets admin rename a 80-product group inline ("Save" persists via PATCH).
// ============================================================
function GroupNameEditor({ group, total, onRenamed }) {
  const [editing, setEditing] = React.useState(false);
  const [name, setName] = React.useState(group?.name || '');
  const [busy, setBusy] = React.useState(false);
  const [err, setErr] = React.useState('');

  React.useEffect(() => { setName(group?.name || ''); setEditing(false); setErr(''); }, [group?.group_id]);

  const save = async () => {
    const v = (name || '').trim();
    if (!v) { setErr('Name is required'); return; }
    setBusy(true); setErr('');
    try {
      await axios.patch(`${API}/admin/product-groups/${group.group_id}`,
        { name: v },
        { headers: getAdminAuthHeaders() }
      );
      onRenamed?.(v);
      setEditing(false);
    } catch (e) {
      setErr(e.response?.data?.detail || 'Failed to rename');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-wrap justify-between items-center gap-2 mb-3 pb-3 border-b border-gray-100">
      <div className="flex items-center gap-2 flex-1 min-w-0">
        {editing ? (
          <>
            <input
              type="text"
              value={name}
              maxLength={120}
              autoFocus
              onChange={e => setName(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') save(); if (e.key === 'Escape') { setEditing(false); setName(group?.name || ''); }}}
              className="flex-1 min-w-0 px-3 py-1.5 text-sm font-bold border border-emerald-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-emerald-200"
              data-testid="mt-group-name-input"
              placeholder="Group name…"
            />
            <button onClick={save} disabled={busy} data-testid="mt-group-name-save" className="text-xs font-bold px-3 py-1.5 bg-emerald-600 text-white rounded-lg disabled:opacity-50">
              {busy ? 'Saving…' : 'Save'}
            </button>
            <button onClick={() => { setEditing(false); setName(group?.name || ''); setErr(''); }} disabled={busy} className="text-xs font-bold px-2 py-1.5 text-gray-500 hover:text-gray-800">Cancel</button>
          </>
        ) : (
          <>
            <h3 className="font-bold text-base truncate" data-testid="mt-group-name">{group?.name || 'Untitled group'}</h3>
            <button onClick={() => setEditing(true)} data-testid="mt-group-name-edit" className="text-emerald-600 hover:text-emerald-800 p-1" title="Rename group">
              <Edit2 size={14} />
            </button>
          </>
        )}
      </div>
      <span className="text-xs text-gray-500 whitespace-nowrap" data-testid="mt-group-total">{total} products</span>
      {err && <p className="w-full text-xs text-red-600">{err}</p>}
    </div>
  );
}

// ============================================================
// Product Edit Modal — with URL Analyze + Fill with AI
// ============================================================
function ProductEditModal({ product, onClose, onSaved }) {
  const [form, setForm] = useState({
    name: product.name || '',
    brand: product.brand || '',
    tagline: product.tagline || '',
    description: product.description || '',
    key_ingredients: product.key_ingredients || '',
    benefits: (product.benefits || []).join('\n'),
    how_to_use: product.how_to_use || '',
    size: product.size || '',
    stock_qty: product.stock_qty ?? 100,
  });
  const [url, setUrl] = useState('');
  const [busy, setBusy] = useState(false);
  const [aiBusy, setAiBusy] = useState(false);
  const [urlBusy, setUrlBusy] = useState(false);
  const [err, setErr] = useState('');

  const analyzeUrl = async () => {
    if (!url.trim()) return;
    setUrlBusy(true); setErr('');
    try {
      const { data } = await axios.post(`${API}/admin/products/analyze-url`,
        { url: url.trim() },
        { headers: getAdminAuthHeaders(), timeout: 60000 }
      );
      setForm(prev => ({
        ...prev,
        name: data.name || prev.name,
        brand: data.brand || prev.brand,
        tagline: data.tagline || prev.tagline,
        description: data.description || prev.description,
        key_ingredients: data.key_ingredients || prev.key_ingredients,
        benefits: (data.benefits || []).join('\n') || prev.benefits,
        how_to_use: data.how_to_use || prev.how_to_use,
        size: data.size || prev.size,
      }));
    } catch (e) {
      setErr(`URL analyze failed: ${e?.response?.data?.detail || e.message}`);
    } finally {
      setUrlBusy(false);
    }
  };

  const fillAI = async () => {
    setAiBusy(true); setErr('');
    try {
      const { data } = await axios.post(`${API}/admin/products/${product.slug}/fill-with-ai`,
        {},
        { headers: getAdminAuthHeaders(), timeout: 60000 }
      );
      const upd = data.updated || {};
      setForm(prev => ({
        ...prev,
        description: upd.description || prev.description,
        key_ingredients: upd.key_ingredients || prev.key_ingredients,
        benefits: (upd.benefits || []).join('\n') || prev.benefits,
        how_to_use: upd.how_to_use || prev.how_to_use,
        tagline: upd.tagline || prev.tagline,
      }));
    } catch (e) {
      setErr(`AI fill failed: ${e?.response?.data?.detail || e.message}`);
    } finally {
      setAiBusy(false);
    }
  };

  const save = async () => {
    setBusy(true); setErr('');
    try {
      const body = {
        name: form.name,
        brand: form.brand,
        tagline: form.tagline,
        description: form.description,
        key_ingredients: form.key_ingredients,
        benefits: form.benefits.split('\n').filter(b => b.trim()),
        how_to_use: form.how_to_use,
        size: form.size,
        stock_qty: Number(form.stock_qty),
        // allow_price_change defaults to false — price stays untouched
      };
      await axios.put(`${API}/admin/products/${product.slug}`, body, { headers: getAdminAuthHeaders() });
      onSaved();
    } catch (e) {
      setErr(`Save failed: ${e?.response?.data?.detail || e.message}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl max-w-3xl w-full max-h-[92vh] overflow-y-auto">
        <div className="flex justify-between items-center p-4 border-b sticky top-0 bg-white z-10">
          <div>
            <h3 className="font-bold">Edit Product</h3>
            <p className="text-xs text-gray-500 font-mono">{product.slug}</p>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-700"><X size={20} /></button>
        </div>

        {/* TOP: Analyze URL */}
        <div className="p-4 bg-blue-50 border-b border-blue-100">
          <label className="block text-xs font-bold text-blue-800 uppercase tracking-wider mb-1.5 flex items-center gap-1.5">
            <LinkIcon size={12} /> Analyze URL (paste brand product URL → AI extracts everything except price)
          </label>
          <div className="flex gap-2">
            <input
              value={url}
              onChange={e => setUrl(e.target.value)}
              data-testid="pe-url-input"
              placeholder="https://www.purplle.com/product/..."
              className="flex-1 border border-blue-300 rounded-lg p-2 text-sm"
            />
            <button onClick={analyzeUrl} disabled={urlBusy || !url.trim()} data-testid="pe-url-analyze" className="bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold px-4 py-2 rounded-lg disabled:opacity-50 inline-flex items-center gap-1.5">
              {urlBusy ? <RefreshCw className="animate-spin" size={14} /> : <LinkIcon size={14} />} Analyze
            </button>
          </div>
        </div>

        <div className="p-4 space-y-3">
          <Row label="Name"><input value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} data-testid="pe-name" className="w-full border border-gray-300 rounded-lg p-2 text-sm" /></Row>
          <Row label="Brand"><input value={form.brand} onChange={e => setForm({ ...form, brand: e.target.value })} data-testid="pe-brand" className="w-full border border-gray-300 rounded-lg p-2 text-sm" /></Row>
          <Row label="Tagline"><input value={form.tagline} onChange={e => setForm({ ...form, tagline: e.target.value })} className="w-full border border-gray-300 rounded-lg p-2 text-sm" /></Row>
          <Row label="Description (long form)"><textarea rows="4" value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} data-testid="pe-desc" className="w-full border border-gray-300 rounded-lg p-2 text-sm" /></Row>
          <Row label="Key Ingredients"><input value={form.key_ingredients} onChange={e => setForm({ ...form, key_ingredients: e.target.value })} className="w-full border border-gray-300 rounded-lg p-2 text-sm" /></Row>
          <Row label="Benefits (one per line)"><textarea rows="3" value={form.benefits} onChange={e => setForm({ ...form, benefits: e.target.value })} className="w-full border border-gray-300 rounded-lg p-2 text-sm font-mono" /></Row>
          <Row label="How to Use"><textarea rows="2" value={form.how_to_use} onChange={e => setForm({ ...form, how_to_use: e.target.value })} className="w-full border border-gray-300 rounded-lg p-2 text-sm" /></Row>
          <div className="grid grid-cols-2 gap-3">
            <Row label="Size"><input value={form.size} onChange={e => setForm({ ...form, size: e.target.value })} className="w-full border border-gray-300 rounded-lg p-2 text-sm" /></Row>
            <Row label="Stock"><input type="number" value={form.stock_qty} onChange={e => setForm({ ...form, stock_qty: e.target.value })} className="w-full border border-gray-300 rounded-lg p-2 text-sm" /></Row>
          </div>

          {/* Price (locked — display only) */}
          <div className="bg-gray-50 border border-gray-200 rounded-lg p-3 text-xs flex justify-between items-center">
            <span className="text-gray-600">🔒 Price is locked here — change in Margin Bulk tab. MRP ₹{product.mrp}, listing ₹{product.prepaid_price}</span>
          </div>

          {err && <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-800">{err}</div>}
        </div>

        {/* BOTTOM: Fill with AI + Save */}
        <div className="p-4 border-t bg-gray-50 sticky bottom-0 flex gap-2 justify-end">
          <button onClick={fillAI} disabled={aiBusy} data-testid="pe-fill-ai" className="bg-purple-600 hover:bg-purple-700 text-white text-sm font-bold px-4 py-2.5 rounded-lg disabled:opacity-50 inline-flex items-center gap-1.5">
            {aiBusy ? <RefreshCw className="animate-spin" size={14} /> : <Sparkles size={14} />} Fill with AI
          </button>
          <button onClick={onClose} className="bg-gray-200 hover:bg-gray-300 text-gray-800 text-sm font-bold px-4 py-2.5 rounded-lg">Cancel</button>
          <button onClick={save} disabled={busy} data-testid="pe-save" className="bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-bold px-6 py-2.5 rounded-lg disabled:opacity-50">
            {busy ? 'Saving...' : 'Save'}
          </button>
        </div>
      </div>
    </div>
  );
}

function Row({ label, children }) {
  return <div><label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-1">{label}</label>{children}</div>;
}

// ============================================================
// 3. Margin Bulk Panel
// ============================================================
function MarginBulkPanel() {
  const [scope, setScope] = useState('niche');
  const [niche, setNiche] = useState('cosmetics');
  const [groupId, setGroupId] = useState('');
  const [category, setCategory] = useState('');
  const [delta, setDelta] = useState(5);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [err, setErr] = useState('');

  const apply = async () => {
    if (!window.confirm(`Apply ${delta > 0 ? '+' : ''}${delta}% to ${scope}? This updates listing prices in DB.`)) return;
    setBusy(true); setResult(null); setErr('');
    try {
      const body = { scope, delta_percent: Number(delta) };
      if (scope === 'niche') body.niche = niche;
      if (scope === 'group') body.group_id = groupId;
      if (scope === 'category') body.category = category;
      const { data } = await axios.post(`${API}/admin/products/margin-bulk`, body, { headers: getAdminAuthHeaders() });
      setResult(data);
    } catch (e) {
      setErr(e?.response?.data?.detail || e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="bg-white rounded-2xl border border-gray-200 p-6 max-w-2xl">
      <h2 className="font-bold text-lg mb-1">Bulk Margin Updater</h2>
      <p className="text-sm text-gray-500 mb-4">Apply a percentage shift to listing prices. +5 raises by 5%; -5 lowers by 5%.</p>

      <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-1">Scope</label>
      <select value={scope} onChange={e => setScope(e.target.value)} data-testid="mt-margin-scope" className="w-full border border-gray-300 rounded-lg p-2.5 mb-3">
        <option value="all">All products</option>
        <option value="niche">By niche</option>
        <option value="group">By product group</option>
        <option value="category">By category slug</option>
      </select>

      {scope === 'niche' && (
        <select value={niche} onChange={e => setNiche(e.target.value)} data-testid="mt-margin-niche" className="w-full border border-gray-300 rounded-lg p-2.5 mb-3">
          <option value="cosmetics">Cosmetics</option>
          <option value="skincare">Skincare</option>
          <option value="anti-aging">Anti-Aging</option>
        </select>
      )}
      {scope === 'group' && (
        <input value={groupId} onChange={e => setGroupId(e.target.value)} placeholder="e.g. grp-cosmetics-001" data-testid="mt-margin-group" className="w-full border border-gray-300 rounded-lg p-2.5 mb-3" />
      )}
      {scope === 'category' && (
        <input value={category} onChange={e => setCategory(e.target.value)} placeholder="e.g. lipstick-gloss" data-testid="mt-margin-cat" className="w-full border border-gray-300 rounded-lg p-2.5 mb-3" />
      )}

      <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-1">Delta % (use negative to lower)</label>
      <div className="flex gap-2 items-center mb-4">
        <button onClick={() => setDelta(Number(delta) - 1)} className="px-3 py-2 bg-gray-100 rounded font-bold">-</button>
        <input
          type="number"
          value={delta}
          onChange={e => setDelta(e.target.value)}
          data-testid="mt-margin-delta"
          className="flex-1 border border-gray-300 rounded-lg p-2.5 text-center text-lg font-bold"
        />
        <button onClick={() => setDelta(Number(delta) + 1)} className="px-3 py-2 bg-gray-100 rounded font-bold">+</button>
      </div>

      <button onClick={apply} disabled={busy} data-testid="mt-margin-apply" className="bg-emerald-600 hover:bg-emerald-700 text-white font-bold py-3 px-8 rounded-xl disabled:opacity-50 inline-flex items-center gap-2">
        {busy ? <RefreshCw className="animate-spin" size={16} /> : <Percent size={16} />}
        Apply Margin
      </button>

      {err && <div className="mt-4 bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-800">{err}</div>}
      {result && (
        <div className="mt-4 bg-emerald-50 border border-emerald-200 rounded-lg p-3 text-sm text-emerald-800">
          ✓ {result.affected} products updated by {result.delta_percent > 0 ? '+' : ''}{result.delta_percent}%
        </div>
      )}
    </div>
  );
}

// ============================================================
// 4. Order Export Panel
// ============================================================
function OrderExportPanel() {
  const download = (niche, sheetType) => {
    const token = localStorage.getItem('admin_session') || '';
    const url = `${API}/admin/orders/export-sheet?niche=${niche}&sheet_type=${sheetType}`;
    // Open with header via fetch then save HTML
    fetch(url, { headers: getAdminAuthHeaders() })
      .then(r => r.text())
      .then(html => {
        const blob = new Blob([html], { type: 'text/html' });
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `${niche}-${sheetType}-${new Date().toISOString().slice(0,10)}.html`;
        a.click();
        // Also open in new tab so user can print directly
        const win = window.open();
        if (win) win.document.write(html);
      });
  };

  return (
    <div className="bg-white rounded-2xl border border-gray-200 p-6">
      <h2 className="font-bold text-lg mb-1">Niche-Segmented Order Downloads</h2>
      <p className="text-sm text-gray-500 mb-5">2 sheets per niche: <b>Dealer</b> (minimal — name/product/qty) and <b>In-House</b> (full — address, phone, prices, AWB). Open the HTML and use browser Print → Save as PDF.</p>

      {['anti-aging', 'skincare', 'cosmetics'].map(niche => (
        <div key={niche} className="border-t border-gray-100 py-4 first:border-t-0">
          <h3 className="font-bold capitalize mb-2">{niche.replace('-', ' ')}</h3>
          <div className="flex gap-2">
            <button
              onClick={() => download(niche, 'dealer')}
              data-testid={`mt-export-${niche}-dealer`}
              className="bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold py-2 px-4 rounded-lg inline-flex items-center gap-2"
            >
              <FileDown size={14} /> Dealer Sheet
            </button>
            <button
              onClick={() => download(niche, 'inhouse')}
              data-testid={`mt-export-${niche}-inhouse`}
              className="bg-gray-800 hover:bg-gray-900 text-white text-sm font-semibold py-2 px-4 rounded-lg inline-flex items-center gap-2"
            >
              <FileDown size={14} /> In-House Sheet
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}

// ============================================================
// 5. Delhivery Sync Panel
// ============================================================
function DelhiverySyncPanel() {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [err, setErr] = useState('');

  const sync = async () => {
    setBusy(true); setResult(null); setErr('');
    try {
      const { data } = await axios.post(`${API}/admin/orders/sync-delhivery`, {}, { headers: getAdminAuthHeaders(), timeout: 120000 });
      setResult(data);
    } catch (e) {
      setErr(e?.response?.data?.detail || e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="bg-white rounded-2xl border border-gray-200 p-6 max-w-2xl">
      <h2 className="font-bold text-lg mb-1">Delhivery Auto-Status Sync</h2>
      <p className="text-sm text-gray-500 mb-4">Pulls latest tracking from Delhivery for every order with an AWB. Updates statuses: <b>shipped → in-transit → delivered / returned</b>.</p>
      <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-xs text-amber-900 mb-4">
        <b>Note:</b> Set <code>DELHIVERY_API_KEY</code> environment variable for this to work. Without it, the call will report "not configured".
      </div>
      <button onClick={sync} disabled={busy} data-testid="mt-delhivery-sync" className="bg-emerald-600 hover:bg-emerald-700 text-white font-bold py-3 px-8 rounded-xl disabled:opacity-50 inline-flex items-center gap-2">
        {busy ? <RefreshCw className="animate-spin" size={16} /> : <Truck size={16} />} Sync Now
      </button>
      {err && <div className="mt-4 bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-800">{err}</div>}
      {result && (
        <div className="mt-4 bg-emerald-50 border border-emerald-200 rounded-lg p-3 text-sm text-emerald-800">
          ✓ Synced {result.synced} orders, updated {result.updated}, errors {result.errors}
        </div>
      )}
    </div>
  );
}
