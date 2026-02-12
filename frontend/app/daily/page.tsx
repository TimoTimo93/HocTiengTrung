"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { apiGet, apiPost } from "@/lib/api";

type BaseMeta = { vocabulary_id?: number; grammar_point_id?: number; review?: boolean };
type OrderToken = string | { id: string; text: string };

type Question =
  | {
      id: string;
      type: "meaning_choice" | "listening_choice" | "grammar_choice" | "reading_mcq" | "cloze_paragraph" | "argument_choice";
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

function beep(ok: boolean) {
  if (typeof window === "undefined") return;
  try {
    const ctx = new (window.AudioContext || (window as any).webkitAudioContext)();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.frequency.value = ok ? 720 : 180;
    gain.gain.value = 0.04;
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.08);
  } catch {}
}

export default function DailyPage() {
  const [info, setInfo] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  const [quizTemplateId, setQuizTemplateId] = useState<number | null>(null);
  const [questions, setQuestions] = useState<Question[]>([]);
  const [idx, setIdx] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  const [typed, setTyped] = useState("");
  const [orderPick, setOrderPick] = useState<string[]>([]);
  const [correctCount, setCorrectCount] = useState(0);
  const [answers, setAnswers] = useState<AnswerItem[]>([]);
  const [finished, setFinished] = useState<any>(null);
  const questionStartRef = useRef<number>(Date.now());

  const q = questions[idx];

  useEffect(() => {
    (async () => {
      try {
        const data = await apiGet<any>("/challenges/today");
        setInfo(data);
      } catch {}
      setLoading(false);
    })();
  }, []);

  async function start() {
    setFinished(null);
    setCorrectCount(0);
    setAnswers([]);
    setIdx(0);
    setPicked(null);
    setTyped("");
    setOrderPick([]);
    questionStartRef.current = Date.now();
    const out = await apiPost<any>("/challenges/today/quiz/start", {});
    setQuizTemplateId(out.quiz_template?.id ?? out.quiz_template_id ?? null);
    setQuestions(out.questions || []);
    setInfo((x: any) => ({ ...(x || {}), challenge: out.challenge || (x?.challenge), date: out.date || x?.date, difficulty: out.difficulty || x?.difficulty }));
  }

  function pick(i: number) {
    if (picked !== null) return;
    setPicked(i);
    const correctIdx = (q as any).answer_index;
    const ok = i === correctIdx;
    beep(ok);
    setCorrectCount((c) => c + (ok ? 1 : 0));

    const spent = Math.max(1, Math.floor((Date.now() - questionStartRef.current) / 1000));
    setAnswers((arr) => [
      ...arr,
      {
        question_id: q.id,
        question_type: (q as any).type,
        is_correct: ok,
        user_answer: (q as any).options?.[i],
        correct_answer: (q as any).options?.[correctIdx],
        time_spent: spent,
        vocabulary_id: (q as any).meta?.vocabulary_id,
        grammar_point_id: (q as any).meta?.grammar_point_id,
        error_type: ok ? undefined : ((q as any).type === "grammar_choice" ? "grammar" : "vocab"),
      },
    ]);

    setTimeout(() => next(), 650);
  }

  function next() {
    setPicked(null);
    setTyped("");
    setOrderPick([]);
    questionStartRef.current = Date.now();
    if (idx + 1 >= questions.length) {
      finish();
      return;
    }
    setIdx((x) => x + 1);
  }

  function orderTokens() {
    const tokens = ((q as any).tokens || []).map((t: any, i: number) =>
      typeof t === "string" ? { id: String(i), text: t } : { id: String(t.id || i), text: t.text }
    );
    const correct = ((q as any).correct_tokens || []).map((t: any, i: number) =>
      typeof t === "string" ? { id: String(i), text: t } : { id: String(t.id || i), text: t.text }
    );
    return { tokens, correct };
  }

  function pickToken(t: any) {
    setOrderPick((arr) => (arr.includes(t.id) ? arr : [...arr, t.id]));
  }
  function resetOrder() {
    setOrderPick([]);
  }
  function submitOrder() {
    const { correct } = orderTokens();
    const ok = correct.length === orderPick.length && correct.every((t: any, i: number) => orderPick[i] === t.id);
    beep(ok);
    setCorrectCount((c) => c + (ok ? 1 : 0));

    const spent = Math.max(1, Math.floor((Date.now() - questionStartRef.current) / 1000));
    setAnswers((arr) => [
      ...arr,
      {
        question_id: q.id,
        question_type: "sentence_order",
        is_correct: ok,
        user_answer: orderPick.join(","),
        correct_answer: correct.map((t: any) => t.id).join(","),
        time_spent: spent,
        vocabulary_id: (q as any).meta?.vocabulary_id,
        grammar_point_id: (q as any).meta?.grammar_point_id,
        error_type: ok ? undefined : "order",
      },
    ]);

    setTimeout(() => next(), 650);
  }

  function submitPinyin() {
    if (!q) return;
    const expected = ((q as any).correct_answer || "").trim().toLowerCase();
    const got = (typed || "").trim().toLowerCase();
    const ok = expected && got === expected;
    beep(ok);
    setCorrectCount((c) => c + (ok ? 1 : 0));

    const spent = Math.max(1, Math.floor((Date.now() - questionStartRef.current) / 1000));
    setAnswers((arr) => [
      ...arr,
      {
        question_id: q.id,
        question_type: "pinyin_input",
        is_correct: ok,
        user_answer: got,
        correct_answer: expected,
        time_spent: spent,
        vocabulary_id: (q as any).meta?.vocabulary_id,
        grammar_point_id: (q as any).meta?.grammar_point_id,
        error_type: ok ? undefined : "pinyin",
      },
    ]);

    setTimeout(() => next(), 650);
  }

  async function finish() {
    try {
      const res = await apiPost<any>("/quizzes/submit", {
        quiz_template_id: quizTemplateId,
        total_questions: questions.length,
        correct_answers: correctCount,
        score: Math.round((correctCount / Math.max(1, questions.length)) * 100),
        time_taken: 0,
        answers,
      });
      // mark challenge completed
      const done = await apiPost<any>("/challenges/today/complete", { quiz_result_id: res.quiz_result_id });
      setFinished({ submit: res, complete: done });
    } catch {
      setFinished({ error: true });
    }
  }

  const progress = useMemo(() => {
    if (!questions.length) return 0;
    return Math.round(((idx + 1) / questions.length) * 100);
  }, [idx, questions.length]);

  const stemDisplay = useMemo(() => {
    const stem = (q as any)?.stem_zh;
    if (!stem) return null;
    return stem;
  }, [q]);

  function renderOptions() {
    if (!q) return null;

    if ((q as any).type === "pinyin_input") {
      return (
        <div className="grid gap-3">
          {(q as any).hanzi ? (
            <div className="rounded-2xl border border-slate-200 bg-white px-4 py-3 text-3xl font-semibold">
              {(q as any).hanzi}
            </div>
          ) : null}
          <div className="flex flex-wrap items-center gap-2">
            <input
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              placeholder="Nhập pinyin..."
              className="w-64 max-w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
            />
            <button
              onClick={submitPinyin}
              className="rounded-full bg-slate-900 px-5 py-2 text-sm text-white shadow-soft hover:opacity-95"
            >
              Trả lời
            </button>
          </div>
          {(q as any).options?.length ? <div className="text-xs text-slate-500">Gợi ý: {(q as any).options.join(" · ")}</div> : null}
        </div>
      );
    }

    if ((q as any).type === "sentence_order") {
      const { tokens, correct } = orderTokens();
      const pickedObjs = orderPick.map((id) => tokens.find((t: any) => t.id === id)).filter(Boolean);
      return (
        <div className="grid gap-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-4">
            <div className="text-xs text-slate-500">Câu bạn đang ghép</div>
            <div className="mt-2 text-lg font-medium">
              {pickedObjs.length ? pickedObjs.map((t: any) => t.text).join("") : <span className="text-slate-400">Chưa chọn</span>}
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            {tokens.map((t: any) => (
              <button
                key={t.id}
                onClick={() => pickToken(t)}
                disabled={orderPick.includes(t.id)}
                className="rounded-full border border-slate-200 bg-white px-3 py-2 text-sm hover:bg-slate-50 disabled:opacity-50"
              >
                {t.text}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap gap-2">
            <button onClick={resetOrder} className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm hover:bg-slate-50">
              Làm lại
            </button>
            <button onClick={submitOrder} className="rounded-full bg-slate-900 px-5 py-2 text-sm text-white shadow-soft hover:opacity-95">
              Kiểm tra
            </button>
          </div>

          <div className="text-xs text-slate-500">Gợi ý: câu đúng có {correct.length} mảnh.</div>
        </div>
      );
    }

    return (
      <div className="grid gap-2">
        {(q as any).options?.map((opt: string, i: number) => {
          const isChosen = picked === i;
          const correctIdx = (q as any).answer_index;
          const show = picked !== null;
          const isCorrect = i === correctIdx;
          return (
            <button
              key={i}
              onClick={() => pick(i)}
              className={[
                "w-full text-left rounded-2xl border px-4 py-3 text-sm transition",
                "bg-white hover:bg-slate-50 border-slate-200",
                show && isCorrect ? "border-emerald-300 bg-emerald-50" : "",
                show && isChosen && !isCorrect ? "border-rose-300 bg-rose-50" : "",
              ].join(" ")}
            >
              {opt}
            </button>
          );
        })}
      </div>
    );
  }

  return (
    <div className="grid gap-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold">Daily Challenge</h2>
          <p className="text-slate-600">
            Mỗi ngày một thử thách nhỏ để giữ streak và tăng tốc tiến bộ. Mix SRS được lấy theo cài đặt của bạn.
          </p>
        </div>
        <Link href="/" className="text-sm text-slate-600 hover:underline">
          ← Trang chủ
        </Link>
      </div>

      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        {loading ? (
          <div className="text-slate-600">Đang tải...</div>
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="grid gap-1">
              <div className="text-sm text-slate-600">Hôm nay: {info?.date || "-"}</div>
              <div className="text-lg font-semibold">{info?.challenge?.challenge_name || "Daily"}</div>
              <div className="text-sm text-slate-600">
                Mức: {info?.difficulty || "-"} · Mục tiêu: {info?.challenge?.target_count || "-"} câu · Thưởng: {info?.challenge?.xp_reward || "-"} XP
              </div>
              {info?.user_daily?.completed ? <div className="text-sm text-emerald-700">✅ Bạn đã hoàn thành hôm nay!</div> : null}
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                onClick={start}
                className="rounded-full bg-slate-900 px-5 py-2.5 text-sm text-white shadow-soft hover:opacity-95"
              >
                {questions.length ? "Làm lại" : "Bắt đầu"}
              </button>
              <Link
                href="/settings"
                className="rounded-full border border-slate-200 bg-white px-5 py-2.5 text-sm hover:bg-slate-50"
              >
                Cài đặt SRS mix
              </Link>
            </div>
          </div>
        )}
      </div>

      {questions.length ? (
        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="flex items-center justify-between gap-3">
            <div className="text-sm text-slate-600">
              Câu {idx + 1}/{questions.length} · Đúng: {correctCount}
            </div>
            <div className="text-xs text-slate-500">Tiến độ: {progress}%</div>
          </div>

          <div className="mt-4 grid gap-4">
            <div className="text-lg font-semibold">{(q as any)?.prompt}</div>
            {stemDisplay ? <div className="rounded-2xl border border-slate-200 bg-white p-4 text-xl">{stemDisplay}</div> : null}
            {(q as any)?.audio_url ? <audio controls src={(q as any).audio_url} className="w-full" /> : null}
            {renderOptions()}
          </div>
        </div>
      ) : null}

      {finished ? (
        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          {finished.error ? (
            <div className="text-rose-700">Có lỗi khi nộp kết quả. Hãy thử lại.</div>
          ) : (
            <div className="grid gap-2">
              <div className="text-lg font-semibold">🎉 Hoàn thành Daily!</div>
              <div className="text-slate-700">
                Thưởng: <b>{finished.complete?.xp_reward ?? "-"}</b> XP · Streak: <b>{finished.complete?.streak_days ?? "-"}</b> ngày
              </div>
              <div className="text-sm text-slate-600">
                Base XP từ quiz: {finished.submit?.base_xp ?? 0}
              </div>
            </div>
          )}
        </div>
      ) : null}
    </div>
  );
}
