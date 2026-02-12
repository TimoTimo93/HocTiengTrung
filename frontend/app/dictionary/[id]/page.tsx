\
"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import { apiGet, apiPost } from "@/lib/api";

type Prefs = {
  showPinyin: boolean;
  script: "simplified" | "traditional";
  ttsRate: number;
  voice: string;
  soundFx: boolean;
};

const KEY = "hsk_prefs_v1";

function loadPrefs(): Prefs {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) return JSON.parse(raw);
  } catch {}
  return { showPinyin: true, script: "simplified", ttsRate: 1, voice: "default", soundFx: true };
}

export default function DictionaryEntryPage() {
  const params = useParams();
  const id = Number(params?.id);
  const [prefs, setPrefs] = useState<Prefs>(loadPrefs());
  const [data, setData] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => setPrefs(loadPrefs()), []);

  useEffect(() => {
    if (!id) return;
    (async () => {
      const res = await apiGet(`/dictionary/entry/${id}`);
      setData(res);
    })();
  }, [id]);

  const entry = data?.entry;
  const domains = data?.domains || [];
  const related = data?.related || [];
  const favorite = Boolean(data?.favorite);

  function textOf(v: any) {
    if (!v) return "";
    return prefs.script === "traditional" ? v.traditional || v.simplified : v.simplified || v.traditional;
  }

  function speak(txt: string) {
    if (!txt || typeof window === "undefined") return;
    const u = new SpeechSynthesisUtterance(txt);
    u.rate = prefs.ttsRate || 1;
    if (prefs.voice && prefs.voice !== "default") {
      const vs = window.speechSynthesis?.getVoices?.() || [];
      const match = vs.find((v) => v.name === prefs.voice);
      if (match) u.voice = match;
    }
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(u);
  }

  async function toggleFavorite() {
    if (!entry?.id) return;
    setBusy(true);
    try {
      if (favorite) await apiPost("/vocab/favorites/remove", { vocabulary_id: entry.id });
      else await apiPost("/vocab/favorites/add", { vocabulary_id: entry.id });
      const res = await apiGet(`/dictionary/entry/${entry.id}`);
      setData(res);
    } finally {
      setBusy(false);
    }
  }

  if (!entry) {
    return (
      <div className="grid gap-4">
        <Link href="/dictionary" className="text-sm text-slate-700 hover:underline">← Quay lại</Link>
        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft text-slate-600">
          Đang tải...
        </div>
      </div>
    );
  }

  return (
    <div className="grid gap-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <Link href="/dictionary" className="text-sm text-slate-700 hover:underline">← Quay lại</Link>
          <h2 className="mt-2 text-3xl font-semibold">{textOf(entry)}</h2>
          {prefs.showPinyin ? <div className="mt-1 text-slate-600">{entry.pinyin}</div> : null}
          <div className="mt-2 text-lg">{entry.vietnamese_meaning}</div>
          <div className="mt-2 flex flex-wrap gap-2 text-xs text-slate-600">
            {entry.hsk_level ? <span className="rounded-full border border-slate-200 bg-white px-3 py-1">HSK {entry.hsk_level}</span> : null}
            {entry.word_type ? <span className="rounded-full border border-slate-200 bg-white px-3 py-1">{entry.word_type}</span> : null}
            {entry.category ? <Link href={`/vocab/topic/${encodeURIComponent(entry.category)}`} className="rounded-full border border-slate-200 bg-white px-3 py-1 hover:bg-slate-50">{entry.category}</Link> : null}
          </div>
        </div>

        <div className="grid gap-2">
          <button
            onClick={() => speak(textOf(entry))}
            className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm hover:bg-slate-50"
          >
            🔊 Nghe (TTS)
          </button>

          <button
            disabled={busy}
            onClick={toggleFavorite}
            className={`rounded-full px-4 py-2 text-sm border shadow-soft ${
              favorite ? "bg-yellow-400/70 border-yellow-300" : "bg-white border-slate-200 hover:bg-slate-50"
            }`}
          >
            {favorite ? "★ Đã lưu" : "☆ Lưu từ"}
          </button>

          <Link
            href={`/practice?mode=lesson&autostart=1&count=20`}
            className="hidden"
          >
            {/* placeholder */}
          </Link>
        </div>
      </div>

      {domains.length ? (
        <section className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="text-sm text-slate-600">Chuyên ngành liên quan</div>
          <div className="mt-3 flex flex-wrap gap-2">
            {domains.map((d: any) => (
              <Link
                key={d.id}
                href={`/vocab/domain/${encodeURIComponent(d.code)}`}
                className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm hover:bg-slate-50"
              >
                {d.name_vi}
              </Link>
            ))}
          </div>
        </section>
      ) : null}

      {entry.example_sentence ? (
        <section className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="text-sm text-slate-600">Ví dụ</div>
          <div className="mt-3 rounded-2xl border border-slate-200 bg-white p-4">
            <div className="font-medium">{entry.example_sentence}</div>
            <div className="mt-1 text-slate-600">{entry.example_translation}</div>
          </div>
        </section>
      ) : null}

      {entry.audio_url ? (
        <section className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="text-sm text-slate-600">Audio</div>
          <audio controls src={entry.audio_url} className="mt-3 w-full" />
        </section>
      ) : null}

      <section className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <div className="flex items-center justify-between gap-3">
          <div>
            <div className="text-lg font-semibold">Từ liên quan</div>
            <div className="text-sm text-slate-600">Gợi ý theo cùng chủ đề/category.</div>
          </div>
          {entry.category ? (
            <Link href={`/vocab/topic/${encodeURIComponent(entry.category)}`} className="text-sm text-slate-900 hover:underline">
              Xem chủ đề →
            </Link>
          ) : null}
        </div>

        <div className="mt-4 grid gap-3 md:grid-cols-3">
          {related.map((v: any) => (
            <Link key={v.id} href={`/dictionary/${v.id}`} className="rounded-2xl border border-slate-200 bg-white p-4 hover:bg-slate-50">
              <div className="font-semibold">{prefs.script === "traditional" ? v.traditional || v.simplified : v.simplified || v.traditional}</div>
              {prefs.showPinyin ? <div className="text-sm text-slate-600">{v.pinyin}</div> : null}
              <div className="text-sm">{v.vietnamese_meaning}</div>
            </Link>
          ))}
          {!related.length ? <div className="text-sm text-slate-600">Chưa có gợi ý.</div> : null}
        </div>
      </section>
    </div>
  );
}
