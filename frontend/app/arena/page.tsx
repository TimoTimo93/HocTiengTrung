"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { apiGet, apiPost } from "@/lib/api";

type BaseMeta = { vocabulary_id?: number; grammar_point_id?: number; review?: boolean };
type OrderToken = string | { id: string; text: string };

type Question =
  | {
      id: string;
      type: "meaning_choice" | "listening_choice" | "grammar_choice";
      prompt: string;
      options: string[];
      answer_index: number;
      pinyin?: string;
      stem_zh?: string;
      audio_url?: string | null;
      explanation?: string | null;
      meta?: BaseMeta & Record<string, any>;
    }
  | {
      id: string;
      type: "pinyin_input";
      prompt: string;
      hanzi?: string;
      options: string[];
      correct_answer?: string;
      meta?: BaseMeta & Record<string, any>;
    }
  | {
      id: string;
      type: "sentence_order";
      prompt: string;
      tokens: OrderToken[];
      correct_tokens?: OrderToken[];
      options: string[];
      meta?: BaseMeta & Record<string, any>;
    };

type AnswerItem = {
  question_id: string;
  question_type: string;
  is_correct: boolean;
  user_answer?: string;
  correct_answer?: string;
  time_spent?: number;
  vocabulary_id?: number;
  grammar_point_id?: number;
  error_type?: string;
};

type Prefs = {
  showPinyin: boolean;
  script: "simplified" | "traditional";
  ttsRate: number;
  voice: string;
  soundFx: boolean;
};

const PREF_KEY = "hsk_prefs_v1";

function loadPrefs(): Prefs {
  try {
    const raw = localStorage.getItem(PREF_KEY);
    if (raw) return JSON.parse(raw);
  } catch {}
  return { showPinyin: true, script: "simplified", ttsRate: 1, voice: "default", soundFx: true };
}

function beep(ok: boolean, enabled: boolean) {
  if (!enabled || typeof window === "undefined") return;
  try {
    const ctx = new (window.AudioContext || (window as any).webkitAudioContext)();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.value = ok ? 880 : 220;
    gain.gain.value = 0.06;
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    setTimeout(() => {
      osc.stop();
      ctx.close();
    }, 120);
  } catch {}
}

function asTokenObj(t: OrderToken, i: number) {
  if (typeof t === "string") return { id: `s${i}`, text: t };
  return t;
}

export default function ArenaPage() {
  const [prefs, setPrefs] = useState<Prefs>(loadPrefs());
  const [mode, setMode] = useState<"vocab" | "grammar" | "mixed">("mixed");
  const [hsk, setHsk] = useState<string>("4");
  const [qn, setQn] = useState<number>(15);

  const [duelId, setDuelId] = useState<number | null>(null);
  const [duelStatus, setDuelStatus] = useState<"idle" | "open" | "matched" | "completed">("idle");
  const [pollInfo, setPollInfo] = useState<any>(null);

  const [questions, setQuestions] = useState<Question[]>([]);
  const [idx, setIdx] = useState<number>(0);
  const [answers, setAnswers] = useState<AnswerItem[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [typed, setTyped] = useState<string>("");
  const [orderTokens, setOrderTokens] = useState<{ id: string; text: string }[]>([]);
  const [orderPick, setOrderPick] = useState<{ id: string; text: string }[]>([]);
  const [done, setDone] = useState<boolean>(false);
  const [result, setResult] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);

  const t0Ref = useRef<number>(Date.now());

  useEffect(() => {
    try {
      localStorage.setItem(PREF_KEY, JSON.stringify(prefs));
    } catch {}
  }, [prefs]);

  async function join() {
    setErr(null);
    setDone(false);
    setResult(null);
    setQuestions([]);
    setAnswers([]);
    setIdx(0);
    setDuelId(null);
    setDuelStatus("idle");
    try {
      const res = await apiPost<{ duel_id: number; status: string }>("/arena/join", {
        mode,
        hsk_band: hsk,
        question_count: qn,
      });
      setDuelId(res.duel_id);
      setDuelStatus(res.status as any);
    } catch (e: any) {
      setErr(e?.message || "Join thất bại");
    }
  }

  // Poll status if open
  useEffect(() => {
    if (!duelId) return;
    if (duelStatus !== "open") return;

    const timer = setInterval(async () => {
      try {
        const s = await apiGet<any>(`/arena/duel/${duelId}/status`);
        setPollInfo(s);
        if (s?.duel?.status === "matched" || s?.duel?.status === "completed") {
          setDuelStatus(s.duel.status);
        }
      } catch {}
    }, 1500);

    return () => clearInterval(timer);
  }, [duelId, duelStatus]);

  // When matched -> fetch frozen quiz
  useEffect(() => {
    if (!duelId) return;
    if (duelStatus !== "matched" && duelStatus !== "completed") return;
    if (questions.length) return;

    (async () => {
      try {
        const q = await apiGet<{ questions: Question[] }>(`/arena/duel/${duelId}/quiz`);
        setQuestions(q.questions || []);
        setIdx(0);
        setAnswers([]);
        t0Ref.current = Date.now();
      } catch (e: any) {
        setErr(e?.message || "Không tải được quiz");
      }
    })();
  }, [duelId, duelStatus, questions.length]);

  const q = questions[idx];

  useEffect(() => {
    setSelected(null);
    setTyped("");
    if (q?.type === "sentence_order") {
      const toks = (q.tokens || []).map(asTokenObj);
      setOrderTokens(toks);
      setOrderPick([]);
    }
    t0Ref.current = Date.now();
  }, [idx, q?.id]);

  function addAnswer(item: AnswerItem) {
    setAnswers((a) => [...a, item]);
  }

  function next() {
    if (idx + 1 >= questions.length) {
      setDone(true);
    } else {
      setIdx((x) => x + 1);
    }
  }

  function submitChoice(choice: number) {
    if (!q) return;
    const ok = choice === (q as any).answer_index;
    beep(ok, prefs.soundFx);
    addAnswer({
      question_id: q.id,
      question_type: q.type,
      is_correct: ok,
      user_answer: String(choice),
      correct_answer: String((q as any).answer_index),
      time_spent: (Date.now() - t0Ref.current) / 1000,
      vocabulary_id: (q.meta as any)?.vocabulary_id,
      grammar_point_id: (q.meta as any)?.grammar_point_id,
      error_type: ok ? undefined : q.type,
    });
    next();
  }

  function submitPinyin() {
    if (!q || q.type !== "pinyin_input") return;
    const ans = typed.trim().toLowerCase();
    const ok = (q.correct_answer || "").trim().toLowerCase() === ans;
    beep(ok, prefs.soundFx);
    addAnswer({
      question_id: q.id,
      question_type: q.type,
      is_correct: ok,
      user_answer: ans,
      correct_answer: q.correct_answer,
      time_spent: (Date.now() - t0Ref.current) / 1000,
      vocabulary_id: (q.meta as any)?.vocabulary_id,
      error_type: ok ? undefined : "pinyin",
    });
    next();
  }

  function clickToken(tok: { id: string; text: string }) {
    setOrderTokens((t) => t.filter((x) => x.id !== tok.id));
    setOrderPick((p) => [...p, tok]);
  }

  function undoToken(tok: { id: string; text: string }) {
    setOrderPick((p) => p.filter((x) => x.id !== tok.id));
    setOrderTokens((t) => [...t, tok]);
  }

  function submitOrder() {
    if (!q || q.type !== "sentence_order") return;
    const user = orderPick.map((x) => x.text).join("");
    const correct = (q.correct_tokens || []).map((t: any, i: number) => asTokenObj(t, i).text).join("");
    const ok = correct && user === correct;
    beep(!!ok, prefs.soundFx);
    addAnswer({
      question_id: q.id,
      question_type: q.type,
      is_correct: !!ok,
      user_answer: user,
      correct_answer: correct,
      time_spent: (Date.now() - t0Ref.current) / 1000,
      error_type: ok ? undefined : "order",
    });
    next();
  }

  const correctCount = useMemo(() => answers.filter((a) => a.is_correct).length, [answers]);

  async function finalize() {
    if (!duelId) return;
    try {
      const total = questions.length;
      const score = Math.round((correctCount / Math.max(1, total)) * 100);

      // save quiz_result
      const submitRes = await apiPost<any>("/quizzes/submit", {
        quiz_template_id: null,
        lesson_id: null,
        unit_id: null,
        total_questions: total,
        correct_answers: correctCount,
        duration_seconds: Math.round((Date.now() - (t0Ref.current || Date.now())) / 1000),
        answers,
      });

      // complete duel
      const duelRes = await apiPost<any>(`/arena/duel/${duelId}/complete`, {
        quiz_result_id: submitRes.quiz_result_id,
        score,
        correct_answers: correctCount,
        total_questions: total,
      });

      setResult({ submitRes, duelRes, score });
      setDuelStatus(duelRes?.status || duelStatus);
    } catch (e: any) {
      setErr(e?.message || "Không lưu được kết quả");
    }
  }

  return (
    <div className="grid gap-6">
      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-2xl font-semibold">Arena</h2>
            <p className="text-slate-600">Đấu trường bất đồng bộ: ghép cặp theo band HSK và so điểm.</p>
          </div>

          <div className="flex flex-wrap gap-2">
            <select className="rounded-full border border-slate-200 bg-white px-3 py-2 text-sm" value={mode} onChange={(e) => setMode(e.target.value as any)}>
              <option value="mixed">Mixed</option>
              <option value="vocab">Vocab</option>
              <option value="grammar">Grammar</option>
            </select>
            <select className="rounded-full border border-slate-200 bg-white px-3 py-2 text-sm" value={hsk} onChange={(e) => setHsk(e.target.value)}>
              {Array.from({ length: 9 }).map((_, i) => (
                <option key={i+1} value={String(i+1)}>HSK {i+1}</option>
              ))}
            </select>
            <input
              type="number"
              className="w-24 rounded-full border border-slate-200 bg-white px-3 py-2 text-sm"
              min={10}
              max={30}
              value={qn}
              onChange={(e) => setQn(Number(e.target.value))}
            />
            <button onClick={join} className="rounded-full bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:opacity-95">
              {duelStatus === "open" ? "Đang chờ..." : "Tìm đối thủ"}
            </button>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3 text-sm text-slate-600">
          {duelId ? (
            <>
              <span className="rounded-full border border-slate-200 bg-white px-3 py-1">Duel #{duelId}</span>
              <span className="rounded-full border border-slate-200 bg-white px-3 py-1">Trạng thái: {duelStatus}</span>
              {pollInfo?.players != null && (
                <span className="rounded-full border border-slate-200 bg-white px-3 py-1">
                  Players: {pollInfo.players} • Done: {pollInfo.completed_players}
                </span>
              )}
            </>
          ) : (
            <span>Chọn mode + HSK rồi bấm “Tìm đối thủ”.</span>
          )}
        </div>

        {err && <div className="mt-4 rounded-2xl border border-rose-200 bg-rose-50 p-3 text-rose-700">{err}</div>}
      </div>

      {questions.length > 0 && !done && q && (
        <div className="rounded-3xl border border-slate-200/70 bg-white/80 p-6 shadow-soft">
          <div className="flex items-center justify-between gap-3">
            <div className="text-sm text-slate-500">Câu {idx + 1}/{questions.length}</div>
            <div className="text-sm font-medium">Đúng: {correctCount}</div>
          </div>

          <div className="mt-4 text-lg font-semibold">{q.prompt}</div>
          {prefs.showPinyin && (q as any).pinyin && <div className="mt-1 text-slate-500">{(q as any).pinyin}</div>}
          {(q as any).stem_zh && <div className="mt-2 rounded-2xl border border-slate-200 bg-slate-50 p-3 text-slate-800">{(q as any).stem_zh}</div>}

          {q.type === "pinyin_input" ? (
            <div className="mt-4 grid gap-3">
              <input
                value={typed}
                onChange={(e) => setTyped(e.target.value)}
                placeholder="Nhập pinyin…"
                className="rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm"
              />
              <button onClick={submitPinyin} className="rounded-full bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:opacity-95">
                Trả lời
              </button>
            </div>
          ) : q.type === "sentence_order" ? (
            <div className="mt-4 grid gap-3">
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3 min-h-[52px] flex flex-wrap gap-2">
                {orderPick.map((t) => (
                  <button key={t.id} onClick={() => undoToken(t)} className="rounded-full bg-white px-3 py-1 border border-slate-200 text-sm hover:bg-slate-50">
                    {t.text}
                  </button>
                ))}
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-3 flex flex-wrap gap-2">
                {orderTokens.map((t) => (
                  <button key={t.id} onClick={() => clickToken(t)} className="rounded-full bg-slate-900 text-white px-3 py-1 text-sm hover:opacity-95">
                    {t.text}
                  </button>
                ))}
              </div>
              <button onClick={submitOrder} className="rounded-full bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:opacity-95">
                Kiểm tra
              </button>
            </div>
          ) : (
            <div className="mt-4 grid gap-2">
              {q.options.map((opt, i) => (
                <button
                  key={i}
                  onClick={() => submitChoice(i)}
                  className="rounded-2xl border border-slate-200 bg-white px-4 py-3 text-left text-sm hover:bg-slate-50"
                >
                  {opt}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {questions.length > 0 && done && (
        <div className="rounded-3xl border border-slate-200/70 bg-white/80 p-6 shadow-soft">
          <h3 className="text-xl font-semibold">Hoàn thành</h3>
          <p className="mt-1 text-slate-600">
            Bạn đúng <b>{correctCount}</b>/{questions.length} câu.
          </p>

          <div className="mt-4 flex flex-wrap gap-2">
            <button onClick={finalize} className="rounded-full bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:opacity-95">
              Gửi kết quả Arena
            </button>
            <button
              onClick={() => {
                setDone(false);
                setIdx(0);
                setAnswers([]);
                setResult(null);
              }}
              className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm hover:bg-slate-50"
            >
              Làm lại (cùng đề)
            </button>
          </div>

          {result && (
            <div className="mt-4 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-emerald-800">
              <div className="font-semibold">Đã lưu!</div>
              <div className="mt-1 text-sm">Score: {result.score}</div>
              {result.duelRes?.status === "completed" && (
                <div className="mt-2 text-sm">
                  Duel đã hoàn tất. XP thưởng:{" "}
                  <code className="rounded bg-white px-2 py-1 border border-emerald-200">
                    {JSON.stringify(result.duelRes.awards)}
                  </code>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <h3 className="text-lg font-semibold">Cài đặt nhanh</h3>
        <div className="mt-4 grid gap-3 md:grid-cols-4">
          <label className="text-sm">
            <div className="text-slate-500 mb-1">Pinyin</div>
            <select className="w-full rounded-2xl border border-slate-200 bg-white px-3 py-2" value={prefs.showPinyin ? "on" : "off"} onChange={(e) => setPrefs((p) => ({ ...p, showPinyin: e.target.value === "on" }))}>
              <option value="on">Hiện</option>
              <option value="off">Ẩn</option>
            </select>
          </label>
          <label className="text-sm">
            <div className="text-slate-500 mb-1">Script</div>
            <select className="w-full rounded-2xl border border-slate-200 bg-white px-3 py-2" value={prefs.script} onChange={(e) => setPrefs((p) => ({ ...p, script: e.target.value as any }))}>
              <option value="simplified">Giản thể</option>
              <option value="traditional">Phồn thể</option>
            </select>
          </label>
          <label className="text-sm">
            <div className="text-slate-500 mb-1">Tốc độ đọc (TTS)</div>
            <input type="number" className="w-full rounded-2xl border border-slate-200 bg-white px-3 py-2" min={0.6} max={1.4} step={0.1} value={prefs.ttsRate} onChange={(e) => setPrefs((p) => ({ ...p, ttsRate: Number(e.target.value) }))} />
          </label>
          <label className="text-sm">
            <div className="text-slate-500 mb-1">Sound FX</div>
            <select className="w-full rounded-2xl border border-slate-200 bg-white px-3 py-2" value={prefs.soundFx ? "on" : "off"} onChange={(e) => setPrefs((p) => ({ ...p, soundFx: e.target.value === "on" }))}>
              <option value="on">Bật</option>
              <option value="off">Tắt</option>
            </select>
          </label>
        </div>
      </div>
    </div>
  );
}
