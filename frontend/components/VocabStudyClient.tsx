"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { apiGet, apiPost } from "@/lib/api";

type Prefs = {
  showPinyin: boolean;
  script: "simplified" | "traditional";
  ttsRate: number;
  voice: string;
  soundFx: boolean;
  vocabView?: "grid" | "flashcard";
};

const KEY = "hsk_prefs_v1";

function loadPrefs(): Prefs {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) return JSON.parse(raw);
  } catch {}
  return { showPinyin: true, script: "simplified", ttsRate: 1, voice: "default", soundFx: true, vocabView: "grid" };
}

function savePrefs(p: Prefs) {
  try {
    localStorage.setItem(KEY, JSON.stringify(p));
  } catch {}
}

export default function VocabStudyClient({
  items,
  title,
  subtitle,
}: {
  items: any[];
  title?: string;
  subtitle?: string;
}) {
  const [prefs, setPrefs] = useState<Prefs>({
    showPinyin: true,
    script: "simplified",
    ttsRate: 1,
    voice: "default",
    soundFx: true,
    vocabView: "grid",
  });
  const [mode, setMode] = useState<"grid" | "flashcard">("grid");
  const [q, setQ] = useState("");
  const [idx, setIdx] = useState(0);
  const [reveal, setReveal] = useState(false);
  const [busy, setBusy] = useState(false);
  const [favoriteIds, setFavoriteIds] = useState<Set<number>>(new Set());

  const audioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    const p = loadPrefs();
    setPrefs(p);
    setMode((p.vocabView as any) || "grid");
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const favs = await apiGet<any[]>("/vocab/favorites/me?limit=1000");
        setFavoriteIds(new Set((favs || []).map((x: any) => Number(x.id))));
      } catch {}
    })();
  }, []);

  useEffect(() => {
    const next = { ...prefs, vocabView: mode };
    setPrefs(next);
    savePrefs(next);
  }, [mode]);

  const filtered = useMemo(() => {
    const qq = q.trim().toLowerCase();
    if (!qq) return items || [];
    return (items || []).filter((v: any) => {
      const s = `${v.simplified || ""} ${v.traditional || ""} ${v.pinyin || ""} ${v.vietnamese_meaning || ""}`.toLowerCase();
      return s.includes(qq);
    });
  }, [items, q]);

  const current = filtered[Math.min(idx, Math.max(0, filtered.length - 1))];

  useEffect(() => {
    if (audioRef.current) {
      try {
        audioRef.current.playbackRate = prefs.ttsRate || 1;
      } catch {}
    }
  }, [prefs.ttsRate, current?.id]);

  function textOf(v: any) {
    if (!v) return "";
    return prefs.script === "traditional" ? v.traditional || v.simplified : v.simplified || v.traditional;
  }

  function speak(v: any) {
    const txt = textOf(v);
    if (!txt || typeof window === "undefined") return;
    const u = new SpeechSynthesisUtterance(txt);
    u.rate = prefs.ttsRate || 1;
    if (prefs.voice && prefs.voice !== "default") {
      const vs = window.speechSynthesis?.getVoices?.() || [];
      const match = vs.find((x) => x.name === prefs.voice);
      if (match) u.voice = match;
    }
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(u);
  }

  async function toggleFavorite(vocabId: number) {
    const isFav = favoriteIds.has(vocabId);
    setBusy(true);
    try {
      if (isFav) await apiPost("/vocab/favorites/remove", { vocabulary_id: vocabId });
      else await apiPost("/vocab/favorites/add", { vocabulary_id: vocabId });
      setFavoriteIds((prev) => {
        const next = new Set(Array.from(prev));
        if (isFav) next.delete(vocabId);
        else next.add(vocabId);
        return next;
      });
    } catch {}
    setBusy(false);
  }

  async function grade(grade: "again" | "good" | "easy") {
    if (!current?.id) return;
    setBusy(true);
    try {
      await apiPost("/srs/grade/me", { vocabulary_id: current.id, grade });
    } catch {}
    setBusy(false);
    // move next
    setReveal(false);
    setIdx((x) => Math.min(x + 1, Math.max(0, filtered.length - 1)));
  }

  function Grid() {
    return (
      <div className="grid gap-3 md:grid-cols-2">
        {filtered.map((v: any) => (
          <div key={v.id} className="rounded-3xl border border-slate-200/70 bg-white/70 p-5 shadow-soft">
            <div className="flex items-center justify-between gap-3">
              <div className="text-xl font-semibold">{textOf(v)}</div>
              <div className="flex items-center gap-2">
                <div className="text-xs text-slate-500">{v.word_type || ""}</div>
                <button
                  disabled={busy}
                  onClick={() => toggleFavorite(v.id)}
                  className={`rounded-full px-3 py-1.5 text-xs border ${
                    favoriteIds.has(v.id) ? "bg-yellow-400/70 border-yellow-300" : "bg-white border-slate-200 hover:bg-slate-50"
                  }`}
                  title="Lưu từ"
                >
                  {favoriteIds.has(v.id) ? "★" : "☆"}
                </button>
              </div>
            </div>

            {prefs.showPinyin ? <div className="text-sm text-slate-600">{v.pinyin}</div> : null}
            <div className="mt-1 text-sm">{v.vietnamese_meaning}</div>

            <div className="mt-3 flex flex-wrap gap-2">
              <button
                onClick={() => speak(v)}
                className="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs hover:bg-slate-50"
              >
                🔊 TTS
              </button>
              {v.audio_url ? (
                <audio ref={audioRef} controls src={v.audio_url} className="w-full" />
              ) : null}
            </div>
          </div>
        ))}
      </div>
    );
  }

  function Flashcard() {
    if (!current) return <div className="text-slate-600">Không có dữ liệu.</div>;
    return (
      <div className="grid gap-4">
        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="flex items-center justify-between gap-3">
            <div>
              <div className="text-xs text-slate-500">
                {idx + 1}/{filtered.length}
              </div>
              <div className="mt-2 text-4xl font-semibold">{textOf(current)}</div>
              {prefs.showPinyin ? <div className="mt-2 text-lg text-slate-600">{current.pinyin}</div> : null}
            </div>
            <div className="grid gap-2">
              <button
                disabled={busy}
                onClick={() => toggleFavorite(current.id)}
                className={`rounded-full px-4 py-2 text-sm border shadow-soft ${
                  favoriteIds.has(current.id) ? "bg-yellow-400/70 border-yellow-300" : "bg-white border-slate-200 hover:bg-slate-50"
                }`}
              >
                {favoriteIds.has(current.id) ? "★ Đã lưu" : "☆ Lưu từ"}
              </button>
              <button
                onClick={() => speak(current)}
                className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm hover:bg-slate-50"
              >
                🔊 Nghe (TTS)
              </button>
              {current.audio_url ? (
                <audio ref={audioRef} controls src={current.audio_url} className="w-72 max-w-full" />
              ) : null}
            </div>
          </div>

          <div className="mt-5">
            {!reveal ? (
              <button
                onClick={() => setReveal(true)}
                className="rounded-full bg-slate-900 px-5 py-2.5 text-sm text-white shadow-soft hover:opacity-95"
              >
                Hiện nghĩa
              </button>
            ) : (
              <div className="grid gap-3">
                <div className="rounded-2xl border border-slate-200 bg-white p-4">
                  <div className="text-sm text-slate-600">Nghĩa</div>
                  <div className="mt-1 text-lg">{current.vietnamese_meaning}</div>
                </div>

                <div className="flex flex-wrap gap-2">
                  <button
                    disabled={busy}
                    onClick={() => grade("again")}
                    className="rounded-full border border-rose-200 bg-white px-4 py-2 text-sm hover:bg-rose-50 disabled:opacity-60"
                  >
                    Lại (Again)
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => grade("good")}
                    className="rounded-full border border-emerald-200 bg-white px-4 py-2 text-sm hover:bg-emerald-50 disabled:opacity-60"
                  >
                    Tốt (Good)
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => grade("easy")}
                    className="rounded-full border border-sky-200 bg-white px-4 py-2 text-sm hover:bg-sky-50 disabled:opacity-60"
                  >
                    Dễ (Easy)
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="flex items-center justify-between text-sm text-slate-600">
          <button
            onClick={() => {
              setReveal(false);
              setIdx((x) => Math.max(0, x - 1));
            }}
            className="hover:underline"
          >
            ← Trước
          </button>
          <button
            onClick={() => {
              setReveal(false);
              setIdx((x) => Math.min(x + 1, Math.max(0, filtered.length - 1)));
            }}
            className="hover:underline"
          >
            Tiếp →
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="grid gap-6">
      {title ? (
        <div>
          <h2 className="text-2xl font-semibold">{title}</h2>
          {subtitle ? <p className="text-slate-600">{subtitle}</p> : null}
        </div>
      ) : null}

      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-4 shadow-soft">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => setMode("grid")}
              className={`rounded-full px-4 py-2 text-sm border ${
                mode === "grid" ? "bg-slate-900 text-white border-slate-900" : "bg-white border-slate-200 hover:bg-slate-50"
              }`}
            >
              Lưới (Grid)
            </button>
            <button
              onClick={() => setMode("flashcard")}
              className={`rounded-full px-4 py-2 text-sm border ${
                mode === "flashcard"
                  ? "bg-slate-900 text-white border-slate-900"
                  : "bg-white border-slate-200 hover:bg-slate-50"
              }`}
            >
              Flashcard (SRS)
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Tìm từ / pinyin / nghĩa..."
              className="w-64 max-w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
            />
            <button
              onClick={() => setPrefs((p) => ({ ...p, showPinyin: !p.showPinyin }))}
              className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm hover:bg-slate-50"
            >
              {prefs.showPinyin ? "Ẩn pinyin" : "Hiện pinyin"}
            </button>
            <select
              value={prefs.script}
              onChange={(e) => setPrefs((p) => ({ ...p, script: e.target.value as any }))}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
            >
              <option value="simplified">Giản thể</option>
              <option value="traditional">Phồn thể</option>
            </select>
          </div>
        </div>
      </div>

      {mode === "grid" ? <Grid /> : <Flashcard />}
    </div>
  );
}
