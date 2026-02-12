"use client";

import { useState } from "react";
import Link from "next/link";
import { apiGet } from "@/lib/api";

export default function ChengyuPage() {
  const [q, setQ] = useState("");
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  async function search() {
    if (!q.trim()) return;
    setLoading(true);
    try {
      const res = await apiGet<any[]>(`/chengyu/search?q=${encodeURIComponent(q)}&limit=30`);
      setItems(res);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="grid gap-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-semibold">Thành ngữ / điển cố (chengyu)</h2>
          <p className="text-slate-600">Tìm theo thành ngữ, pinyin, hoặc nghĩa.</p>
        </div>
        <Link href="/vocab" className="text-sm text-slate-600 hover:underline">
          ← Từ vựng
        </Link>
      </div>

      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <div className="flex gap-2">
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            className="flex-1 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm"
            placeholder="VD: 画蛇添足 / hua she tian zu ..."
          />
          <button onClick={search} className="rounded-2xl bg-slate-900 px-5 py-3 text-sm text-white shadow-soft">
            {loading ? "..." : "Tìm"}
          </button>
        </div>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        {items.map((x: any) => (
          <div key={x.id} className="rounded-3xl border border-slate-200/70 bg-white/70 p-5 shadow-soft">
            <div className="text-xl font-semibold">{x.chengyu}</div>
            {x.pinyin ? <div className="text-sm text-slate-600">{x.pinyin}</div> : null}
            {x.meaning ? <div className="mt-1 text-sm">{x.meaning}</div> : null}
            {x.explanation_vi ? (
              <div className="mt-3 rounded-2xl bg-white border border-slate-200 p-3 text-sm text-slate-700">
                {x.explanation_vi}
              </div>
            ) : null}
          </div>
        ))}
      </div>
    </div>
  );
}
