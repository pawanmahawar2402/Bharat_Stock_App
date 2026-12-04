'use client';

import React, { useEffect, useState } from 'react';
import { Search } from 'lucide-react';
import { RefreshCw } from 'lucide-react';
import { api } from '@/lib/api';
import { formatNumber, formatPct } from '@/lib/formatters';

const RATING_STYLE: Record<string, string> = {
  Bullish: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 border-emerald-300 dark:border-emerald-800',
  Bearish: 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300 border-rose-300 dark:border-rose-800',
  Neutral: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300 border-slate-300 dark:border-slate-700',
};


function CommodityCard({ c }: { c: any }) {
  return (
    <div className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-3">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="font-bold text-slate-900 dark:text-slate-100">{c.name}</h3>
          <p className="text-[11px] text-slate-500">{c.ticker} • {c.unit}</p>
        </div>
        {c.error ? (
          <span className="text-xs text-slate-500">{c.error}</span>
        ) : (
          <span className={`px-3 py-1 rounded-full text-xs font-bold border ${RATING_STYLE[c.rating] || RATING_STYLE.Neutral}`}>{c.rating}</span>
        )}
      </div>
      {!c.error && (
        <>
          <div className="grid grid-cols-4 gap-2 text-xs">
            <div><div className="text-slate-500">Last</div><div className="font-semibold">{formatNumber(c.metrics.last)}</div></div>
            <div><div className="text-slate-500">1 month</div><div className="font-semibold">{formatPct(c.metrics.return_1m_pct)}</div></div>
            <div><div className="text-slate-500">3 months</div><div className="font-semibold">{formatPct(c.metrics.return_3m_pct)}</div></div>
            <div><div className="text-slate-500">RSI (14)</div><div className="font-semibold">{formatNumber(c.metrics.rsi14)}</div></div>
          </div>
          <ul className="space-y-1.5 text-xs text-slate-700 dark:text-slate-300">
            {c.reasons.map((r: string, i: number) => (
              <li key={i} className="flex gap-2"><span className="text-indigo-500 font-bold">•</span><span>{r}</span></li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

export default function CommoditiesTab() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState<string>('');
  const [found, setFound] = useState<any>(null);
  const [searching, setSearching] = useState<boolean>(false);

  const search = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) { setFound(null); return; }
    setSearching(true);
    try {
      setFound(await api.searchCommodity(query.trim()));
    } catch {
      setFound({ found: false, message: 'Search failed. Try again in a moment.' });
    } finally {
      setSearching(false);
    }
  };

  const load = async () => {
    setLoading(true);
    try {
      setData(await api.getCommodityOutlook());
      setError(null);
    } catch {
      setError('Could not load commodity data. Try again in a moment.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  return (
    <div className="space-y-6 pb-12">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900 dark:text-slate-100">Commodity Outlook</h2>
          <p className="text-sm text-slate-500 mt-1">
            Trend, momentum and macro reasons for each commodity. {data?.note}
          </p>
        </div>
        <button onClick={load} disabled={loading} className="flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white self-start">
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} /> Refresh
        </button>
      </div>

      <form onSubmit={search} className="flex gap-2 max-w-md">
        <div className="relative flex-1">
          <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search a commodity, e.g. jeera, sugar, gold"
            className="w-full pl-9 pr-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950" />
        </div>
        <button type="submit" disabled={searching} className="px-4 py-2 text-xs font-semibold rounded-lg bg-indigo-600 text-white disabled:opacity-60">Search</button>
      </form>

      {found && !found.found && (
        <div className="p-4 rounded-xl bg-amber-50 dark:bg-amber-950/30 text-xs text-amber-900 dark:text-amber-200">{found.message}</div>
      )}

      {found?.found && found.outlook && (
        <div className="max-w-2xl">
          <CommodityCard c={found.outlook} />
        </div>
      )}

      {error && <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/30 text-xs text-rose-800 dark:text-rose-200">{error}</div>}
      {loading && !data && <div className="text-sm text-slate-500">Loading commodity data…</div>}

      {data?.commodities && ['Grocery', 'Metals', 'Energy', 'Other'].map((g) => {
        const rows = data.commodities.filter((c: any) => c.group === g);
        if (!rows.length) return null;
        return (
          <div key={g} className="space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">{g}</h3>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
              {rows.map((c: any) => <CommodityCard key={c.ticker} c={c} />)}
            </div>
          </div>
        );
      })}
    </div>
  );
}
