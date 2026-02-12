"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { apiGet, apiPost } from "@/lib/api";

type BaseMeta = { vocabulary_id?: number; grammar_point_id?: number; review?: boolean };

type OrderToken = string | { id: string; text: string };

type Question =
  | {
      id: string;
      type:
        | "meaning_choice"
        | "listening_choice"
        | "grammar_choice"
        | "reading_mcq"
        | "cloze_paragraph"
        | "argument_choice";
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

type Course = { id: number; code: string; title: string; description?: string };
type Unit = { id: number; unit_num: number; title: string; description?: string };
type UnitSkill = { id: number; skill_num: number; skill_type: string; lesson_id?: number; title?: string; description?: string };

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

export default function PracticePage() {
  const searchParams = useSearchParams();
  const [prefs, setPrefs] = useState<Prefs>({
    showPinyin: true,
    script: "simplified",
    ttsRate: 1,
    voice: "default",
    soundFx: true,
  });

  // Modes (UI)
  const [mode, setMode] = useState<"lesson" | "unit_checkpoint" | "srs_review" | "hsk_quick" | "weakness" | "domain" | "grammar_focus">("lesson");

  // Practice modes
  const [domainsList, setDomainsList] = useState<{id:number;code:string;name_vi:string}[]>([]);
  const [domainId, setDomainId] = useState<number | null>(null);
  const [grammarBand, setGrammarBand] = useState<string>("4");

// Guided selectors
  const [courses, setCourses] = useState<Course[]>([]);
  const [courseCode, setCourseCode] = useState<string>("HSK1");
  const [units, setUnits] = useState<Unit[]>([]);
  const [unitId, setUnitId] = useState<number | null>(null);
  const [skills, setSkills] = useState<UnitSkill[]>([]);
  const [lessonId, setLessonId] = useState<number | null>(null);


  useEffect(() => {
    (async () => {
      try {
        const ds: any[] = await apiGet<any[]>("/domains");
        setDomainsList((ds || []).map((d: any) => ({ id: d.id, code: d.code, name_vi: d.name_vi })));
        if ((ds || []).length) setDomainId((ds[0] as any).id);
      } catch {}
    })();
  }, []);

  // Quick mode
  const [quickLevel, setQuickLevel] = useState<number>(1);

  // Search lesson
  const [searchQ, setSearchQ] = useState<string>("");
  const [searchResults, setSearchResults] = useState<any[]>([]);

  // Quiz runtime
  const [questions, setQuestions] = useState<Question[]>([]);
  const [idx, setIdx] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  const [typed, setTyped] = useState("");
  const [orderPick, setOrderPick] = useState<string[]>([]);
  const [correctCount, setCorrectCount] = useState(0);
  const [showResult, setShowResult] = useState(false);
  const [answers, setAnswers] = useState<AnswerItem[]>([]);
  const [quizTemplateId, setQuizTemplateId] = useState<number | null>(null);
  const [questionCount, setQuestionCount] = useState<string>("20");

  // NEW: review ratio (SRS mix %) for lesson/checkpoint
  const [reviewRatio, setReviewRatio] = useState<number>(20);
  const [autoStart, setAutoStart] = useState(false);
  const [autoStarted, setAutoStarted] = useState(false);

  const q = questions[idx];
  const questionStartRef = useRef<number>(Date.now());

  useEffect(() => setPrefs(loadPrefs()), []);

  // parse query params: /practice?mode=...&lesson=...&unit=...&domainId=...&band=...&autostart=1&count=20
  useEffect(() => {
    if (!searchParams) return;
    const m = (searchParams.get("mode") || "").toLowerCase();
    const lesson = searchParams.get("lesson");
    const unit = searchParams.get("unit");
    const domainIdQ = searchParams.get("domainId");
    const band = searchParams.get("band");
    const hsk = searchParams.get("hsk");
    const count = searchParams.get("count");
    const auto = searchParams.get("autostart") === "1";

    if (count) setQuestionCount(String(count));

    if (lesson) {
      setMode("lesson");
      setLessonId(Number(lesson));
    }
    if (unit) {
      setMode("unit_checkpoint");
      setUnitId(Number(unit));
    }

    if (m === "srs") setMode("srs_review");
    if (m === "weakness") setMode("weakness");
    if (m === "domain") setMode("domain");
    if (m === "grammar") setMode("grammar_focus");
    if (m === "hsk") setMode("hsk_quick");

    if (domainIdQ) setDomainId(Number(domainIdQ));
    if (band) setGrammarBand(String(band));
    if (hsk) setQuickLevel(Number(hsk));

    if (auto) setAutoStart(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  // Load courses
  useEffect(() => {
    (async () => {
      try {
        const cs = await apiGet<Course[]>("/courses");
        setCourses(cs || []);
        const pick = (cs || []).find((c) => c.code === courseCode) || (cs || [])[0];
        if (pick?.code) setCourseCode(pick.code);
      } catch {}
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Load units when course changes
  useEffect(() => {
    if (!courseCode) return;
    (async () => {
      try {
        const us = await apiGet<Unit[]>(`/courses/${encodeURIComponent(courseCode)}/units`);
        setUnits(us || []);
        const first = (us || [])[0];
        setUnitId(first?.id ?? null);
      } catch {
        setUnits([]);
        setUnitId(null);
      }
    })();
  }, [courseCode]);

  // Load skills when unit changes
  useEffect(() => {
    if (!unitId) {
      setSkills([]);
      setLessonId(null);
      return;
    }
    (async () => {
      try {
        const sk = await apiGet<UnitSkill[]>(`/units/${unitId}/skills`);
        setSkills(sk || []);
        const firstLesson = (sk || []).find((s) => !!s.lesson_id)?.lesson_id ?? null;
        setLessonId(firstLesson);
      } catch {
        setSkills([]);
        setLessonId(null);
      }
    })();
  }, [unitId]);

  // Lesson search
  useEffect(() => {
    const t = setTimeout(() => {
      const qq = searchQ.trim();
      if (!qq) {
        setSearchResults([]);
        return;
      }
      apiGet<any[]>(`/lessons/search?q=${encodeURIComponent(qq)}&limit=20`)
        .then((rows) => setSearchResults(rows || []))
        .catch(() => setSearchResults([]));
    }, 250);
    return () => clearTimeout(t);
  }, [searchQ]);

  const reviewBadge = useMemo(() => {
    const m: any = (q as any)?.meta;
    return m?.review ? "Ôn tập (SRS)" : null;
  }, [q]);

  function resetRun() {
    setIdx(0);
    setCorrectCount(0);
    setPicked(null);
    setTyped("");
    setOrderPick([]);
    setShowResult(false);
    setAnswers([]);
    questionStartRef.current = Date.now();
  }

  async function pickRandomLessonByHSK(level: number) {
    try {
      const ls = await apiGet<any[]>(`/lessons/by-hsk/${level}?limit=300`);
      const arr = ls || [];
      if (arr.length === 0) return null;
      const r = arr[Math.floor(Math.random() * arr.length)];
      return r?.id ?? null;
    } catch {
      return null;
    }
  }

  async function start(opts?: { reviewRatio?: number }) {
    resetRun();

    const rr = (opts?.reviewRatio ?? reviewRatio);
    let payload: any = {};

    if (mode === "weakness") {
      const res = await apiPost<any>("/practice/weakness/start", { question_count: Number(questionCount || "20") });
      setQuizTemplateId(res?.quiz_template?.id ?? null);
      setQuestions(res.questions || []);
      return;
    } else if (mode === "domain") {
      if (!domainId) return;
      const res = await apiPost<any>("/practice/domain/start", { domain_id: domainId, question_count: Number(questionCount || "20") });
      setQuizTemplateId(res?.quiz_template?.id ?? null);
      setQuestions(res.questions || []);
      return;
    } else if (mode === "grammar_focus") {
      const res = await apiPost<any>("/practice/grammar/start", { hsk_band: grammarBand, question_count: Number(questionCount || "20") });
      setQuizTemplateId(res?.quiz_template?.id ?? null);
      setQuestions(res.questions || []);
      return;
    }

    if (mode === "srs_review") {
      payload = { scope: "srs_review", question_count: Number(questionCount || "20") };
    } else if (mode === "unit_checkpoint") {
      if (!unitId) return;
      payload = { scope: "unit_checkpoint", unit_id: unitId, review_ratio: rr / 100.0 };
    } else {
      let lid = lessonId;
      if (mode === "hsk_quick") lid = await pickRandomLessonByHSK(quickLevel);
      if (!lid) return;
      payload = { scope: "lesson", lesson_id: Number(lid), review_ratio: rr / 100.0 };
    }

    const res = await apiPost<any>("/quizzes/start", payload);
    setQuizTemplateId(res?.quiz_template?.id ?? null);
    setQuestions(res.questions || []);
  }

  // auto-start runner (only once)
  useEffect(() => {
    if (!autoStart || autoStarted) return;

    // wait for required selectors to be ready
    if (mode === "domain" && !domainId) return;
    if (mode === "lesson" && !lessonId) return;
    if (mode === "unit_checkpoint" && !unitId) return;

    setAutoStarted(true);
    start();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoStart, autoStarted, mode, domainId, lessonId, unitId, grammarBand, quickLevel]);

  }

  function commitAnswer(isCorrect: boolean, userAnswer?: string, correctAnswer?: string) {
    const meta: any = (q as any)?.meta || {};
    const timeSpent = Math.max(0, Date.now() - questionStartRef.current);
    const a: AnswerItem = {
      question_id: (q as any).id,
      question_type: (q as any).type,
      is_correct: isCorrect,
      user_answer: userAnswer,
      correct_answer: correctAnswer,
      vocabulary_id: meta?.vocabulary_id,
      grammar_point_id: meta?.grammar_point_id,
      error_type: meta?.grammar_point_id ? "grammar" : "vocab",
      time_spent: timeSpent,
    };
    setAnswers((xs) => [...xs, a]);
    beep(isCorrect, !!prefs.soundFx);
  }

  function pick(i: number) {
    if (!q || (q as any).type === "pinyin_input" || (q as any).type === "sentence_order") return;
    if (picked !== null) return;
    setPicked(i);
    const isCorrect = i === (q as any).answer_index;
    if (isCorrect) setCorrectCount((x) => x + 1);
    commitAnswer(isCorrect, String(i), String((q as any).answer_index));
  }

  function submitPinyin() {
    if (!q || (q as any).type !== "pinyin_input") return;
    const correct = ((q as any).correct_answer || "").trim().toLowerCase();
    const ua = typed.trim().toLowerCase();
    const isCorrect = ua === correct && correct.length > 0;
    if (isCorrect) setCorrectCount((x) => x + 1);
    commitAnswer(isCorrect, ua, correct);
  }

  function orderTokens() {
    if (!q || (q as any).type !== "sentence_order") return { tokens: [], correct: [] as any[] };
    const toks = ((q as any).tokens || []).map(asTokenObj);
    const correct = (((q as any).correct_tokens || []) as OrderToken[]).map(asTokenObj);
    return { tokens: toks, correct };
  }

  function pickToken(tok: any) {
    if (!q || (q as any).type !== "sentence_order") return;
    const id = tok?.id ?? String(tok);
    if (orderPick.includes(id)) return;
    setOrderPick((xs) => [...xs, id]);
  }

  function resetOrder() {
    setOrderPick([]);
  }

  function submitOrder() {
    if (!q || (q as any).type !== "sentence_order") return;
    const { correct } = orderTokens();
    const correctIds = (correct || []).map((t: any) => t.id);
    const isCorrect = orderPick.join(",") === correctIds.join(",");
    if (isCorrect) setCorrectCount((x) => x + 1);
    commitAnswer(isCorrect, orderPick.join(","), correctIds.join(","));
  }

  async function finish() {
    setShowResult(true);
    try {
      await apiPost<any>("/quizzes/submit", {
        quiz_template_id: quizTemplateId,
        total_questions: questions.length,
        correct_answers: correctCount,
        score: correctCount,
        time_taken: 0,
        answers,
      });
    } catch {}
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
          <h2 className="text-2xl font-semibold">Luyện tập</h2>
          <p className="text-slate-600">
            Quiz engine sinh câu hỏi từ DB (vocab + grammar + story). Bạn có thể chỉnh % ôn tập SRS để tăng tốc nhớ lâu mà vẫn học bài mới.
          </p>
        </div>
        <Link href="/" className="text-sm text-slate-600 hover:underline">
          ← Trang chủ
        </Link>
      </div>

      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <div className="grid gap-4">
          <div className="flex flex-wrap items-end gap-3">
            <div className="grid gap-1">
              <label className="text-sm text-slate-600">Chế độ</label>
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value as any)}
                className="w-56 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
              >
                <option value="lesson">Luyện theo bài (Lesson)</option>
                <option value="unit_checkpoint">Checkpoint theo unit</option>
                <option value="srs_review">Ôn tập SRS (100% review)</option>
                <option value="hsk_quick">Luyện nhanh theo HSK (random lesson)</option>
                <option value="weakness">Weakness Trainer (tập trung chỗ yếu)</option>
                <option value="domain">Luyện theo chuyên ngành (Domain)</option>
                <option value="grammar_focus">Luyện ngữ pháp (Grammar focus)</option>
              </select>
            </div>

            {mode === "lesson" || mode === "unit_checkpoint" || mode === "hsk_quick" ? (
              <div className="grid gap-1">
                <label className="text-sm text-slate-600">% ôn tập SRS</label>
                <select
                  value={reviewRatio}
                  onChange={(e) => setReviewRatio(Number(e.target.value))}
                  className="w-40 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                >
                  {[0, 10, 20, 30, 40, 50, 70, 100].map((n) => (
                    <option key={n} value={n}>
                      {n}%
                    </option>
                  ))}
                </select>
              </div>
            ) : null}

            {mode === "lesson" || mode === "unit_checkpoint" ? (
              <>
                <div className="grid gap-1">
                  <label className="text-sm text-slate-600">Course</label>
                  <select
                    value={courseCode}
                    onChange={(e) => setCourseCode(e.target.value)}
                    className="w-56 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                  >
                    {courses.map((c) => (
                      <option key={c.code} value={c.code}>
                        {c.code} • {c.title}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="grid gap-1">
                  <label className="text-sm text-slate-600">Unit</label>
                  <select
                    value={unitId ?? ""}
                    onChange={(e) => setUnitId(e.target.value ? Number(e.target.value) : null)}
                    className="w-56 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                  >
                    {units.map((u) => (
                      <option key={u.id} value={u.id}>
                        Unit {u.unit_num} • {u.title}
                      </option>
                    ))}
                  </select>
                </div>

                {mode === "lesson" ? (
                  <div className="grid gap-1">
                    <label className="text-sm text-slate-600">Lesson</label>
                    <select
                      value={lessonId ?? ""}
                      onChange={(e) => setLessonId(e.target.value ? Number(e.target.value) : null)}
                      className="w-72 max-w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                    >
                      {skills
                        .filter((s) => !!s.lesson_id)
                        .map((s) => (
                          <option key={s.id} value={s.lesson_id}>
                            Bài {(s.skill_num ?? "")} • {s.title}
                          </option>
                        ))}
                    </select>
                  </div>
                ) : null}
              </>
            ) : null}

            {mode === "hsk_quick" ? (
              <div className="grid gap-1">
                <label className="text-sm text-slate-600">HSK level</label>
                <select
                  value={quickLevel}
                  onChange={(e) => setQuickLevel(Number(e.target.value))}
                  className="w-40 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                >
                  {[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => (
                    <option key={n} value={n}>
                      HSK {n}
                    </option>
                  ))}
                </select>
              </div>
            ) : null}

            {mode === "srs_review" || mode === "weakness" || mode === "domain" || mode === "grammar_focus" ? (
              <div className="grid gap-1">
                <label className="text-sm text-slate-600">Số câu</label>
                <input
                  value={questionCount}
                  onChange={(e) => setQuestionCount(e.target.value)}
                  className="w-40 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                  placeholder="VD: 20"
                />
              
            {mode === "domain" ? (
              <div className="grid gap-1">
                <label className="text-sm text-slate-600">Chọn chuyên ngành</label>
                <select
                  value={domainId ?? ""}
                  onChange={(e) => setDomainId(Number(e.target.value))}
                  className="w-56 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                >
                  {domainsList.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name_vi}
                    </option>
                  ))}
                </select>
              </div>
            ) : null}

            {mode === "grammar_focus" ? (
              <div className="grid gap-1">
                <label className="text-sm text-slate-600">HSK Band</label>
                <select
                  value={grammarBand}
                  onChange={(e) => setGrammarBand(e.target.value)}
                  className="w-40 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                >
                  {["1","2","3","4","5","6","7-9"].map((b) => (
                    <option key={b} value={b}>
                      HSK {b}
                    </option>
                  ))}
                </select>
              </div>
            ) : null}

</div>
            ) : null}

            <div className="flex flex-wrap items-center gap-2">
            <button onClick={() => start()} className="rounded-full bg-slate-900 px-5 py-2.5 text-sm text-white shadow-soft hover:opacity-95">
              Bắt đầu
            </button>

            {/* Quick: force 100% SRS mix inside current scope (lesson/unit) */}
            {(mode === "lesson" || mode === "unit_checkpoint" || mode === "hsk_quick") ? (
              <button
                onClick={() => start({ reviewRatio: 100 })}
                className="rounded-full border border-slate-200 bg-white px-5 py-2.5 text-sm text-slate-900 shadow-soft hover:bg-slate-50"
                title="Lấy toàn bộ câu hỏi từ SRS (nếu có). Nếu thiếu item đến hạn, hệ thống sẽ bù bằng nội dung bài."
              >
                Ôn 100% (SRS)
              </button>
            ) : null}
          </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="text-sm text-slate-600">Tìm bài nhanh:</div>
            <div className="flex items-center gap-2">
              <input
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder="VD: 'ăn', 'du lịch', 'bệnh viện'..."
                className="w-80 max-w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
              />
              {searchResults.length > 0 ? (
                <div className="relative">
                  <div className="absolute right-0 mt-2 w-[520px] max-w-[90vw] rounded-2xl border border-slate-200 bg-white shadow-soft overflow-hidden z-20">
                    <div className="max-h-72 overflow-auto">
                      {searchResults.map((r) => (
                        <button
                          key={r.id}
                          onClick={() => {
                            setMode("lesson");
                            setLessonId(r.id);
                            setSearchQ("");
                            setSearchResults([]);
                          }}
                          className="w-full text-left px-4 py-3 text-sm hover:bg-slate-50 border-b border-slate-100 last:border-b-0"
                        >
                          <div className="font-medium">{r.title}</div>
                          <div className="text-xs text-slate-500">
                            HSK {r.hsk_level} • Bài {r.lesson_num} • #{r.id}
                          </div>
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              ) : null}
            </div>
          </div>
        </div>
      </div>

      {questions.length > 0 && !showResult && q && (
        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="flex items-start justify-between gap-4">
            <div className="grid gap-2">
              <div className="text-sm text-slate-500">
                Câu {idx + 1}/{questions.length} •{" "}
                <span className="font-medium text-slate-700">{(q as any).type}</span>
                {reviewBadge && (
                  <span className="ml-2 inline-flex items-center rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700 ring-1 ring-amber-200">
                    {reviewBadge}
                  </span>
                )}
              </div>

              <div className="text-lg font-semibold whitespace-pre-wrap">{(q as any).prompt}</div>

              {(q as any).stem_zh ? (
                <div className="rounded-2xl border border-slate-200 bg-white px-4 py-3 font-medium text-slate-900 whitespace-pre-wrap">
                  {(q as any).stem_zh}
                </div>
              ) : null}

              {(q as any).pinyin && prefs.showPinyin ? <div className="text-slate-600">{(q as any).pinyin}</div> : null}

              {(q as any).audio_url ? <audio controls src={(q as any).audio_url} className="w-80 max-w-full" /> : null}

              {(q as any).explanation && picked !== null ? (
                <div className="rounded-2xl border border-slate-200 bg-white p-4 text-sm text-slate-700 whitespace-pre-wrap">
                  <div className="text-xs text-slate-500 mb-1">Giải thích</div>
                  {(q as any).explanation}
                </div>
              ) : null}
            </div>

            <div className="text-right">
              <div className="text-xs text-slate-500">Đúng</div>
              <div className="text-2xl font-semibold">{correctCount}</div>
            </div>
          </div>

          <div className="mt-5 grid gap-4">
            {renderOptions()}

            <div className="flex justify-end">
              <button onClick={next} className="rounded-full bg-slate-900 px-5 py-2.5 text-sm text-white shadow-soft hover:opacity-95">
                Tiếp →
              </button>
            </div>
          </div>
        </div>
      )}

      {showResult && (
        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <h3 className="text-lg font-semibold">Kết quả</h3>
          <p className="mt-1 text-slate-600">
            Bạn đúng <span className="font-medium">{correctCount}</span> / <span className="font-medium">{questions.length}</span> câu.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            <button onClick={start} className="rounded-full bg-slate-900 px-5 py-2.5 text-sm text-white shadow-soft hover:opacity-95">
              Làm lại
            </button>
            <Link href="/roadmap" className="rounded-full border border-slate-200 bg-white px-5 py-2.5 text-sm hover:bg-slate-50">
              Về lộ trình
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
