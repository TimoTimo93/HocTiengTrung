"use client";

import Link from "next/link";
import { useState } from "react";
import { apiGet } from "@/lib/api";

export default function DictionaryPage() {
  const [q, setQ] = useState("");
  const [results, setResults] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  async function search() {
    if (!q.trim()) return;
    setLoading(true);
    try {
      const res = await apiGet<any[]>(`/dictionary/search?q=${encodeURIComponent(q)}&limit=30`);
      setResults(res);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="grid gap-6">
      <div>
        <h2 className="text-2xl font-semibold">Từ điển</h2>
        <p className="text-slate-600">Tra cứu theo chữ Hán, pinyin, hoặc nghĩa tiếng Việt.</p>
      </div>

      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <div className="flex gap-2">
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            className="flex-1 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm"
            placeholder="VD: 环境 / huanjing / môi trường ..."
          />
          <button onClick={search} className="rounded-2xl bg-slate-900 px-5 py-3 text-sm text-white shadow-soft">
            {loading ? "..." : "Tìm"}
          </button>
        </div>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        {results.map((v) => (
          <Link href={`/dictionary/${v.id}`} key={v.id} className="rounded-3xl border border-slate-200/70 bg-white/70 p-5 shadow-soft hover:bg-slate-50">
            <div className="flex items-center justify-between">
              <div className="text-xl font-semibold">{v.simplified}</div>
              <div className="text-xs text-slate-500">HSK {v.hsk_level}</div>
            </div>
            <div className="text-sm text-slate-600">{v.pinyin}</div>
            <div className="mt-1 text-sm">{v.vietnamese_meaning}</div>
            {v.example_sentence ? (
              <div className="mt-3 rounded-2xl bg-white border border-slate-200 p-3 text-sm">
                <div className="font-medium">{v.example_sentence}</div>
                <div className="mt-1 text-slate-600">{v.example_translation}</div>
              </div>
            ) : null}
            {v.audio_url ? <audio controls src={v.audio_url} className="mt-3 w-full" /> : null}
          </Link>
        ))}
      </div>
    </div>
  );
}
