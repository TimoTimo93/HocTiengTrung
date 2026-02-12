\
"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import { apiGet } from "@/lib/api";
import VocabStudyClient from "@/components/VocabStudyClient";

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

const STEPS = ["Từ vựng", "Ngữ pháp", "Hội thoại", "Micro-story", "Văn hoá", "Quiz"];

export default function LearnLessonPage() {
  const params = useParams();
  const lessonId = Number(params?.lessonId);
  const [prefs, setPrefs] = useState<Prefs>(loadPrefs());
  const [data, setData] = useState<any>(null);
  const [step, setStep] = useState(0);

  useEffect(() => setPrefs(loadPrefs()), []);

  useEffect(() => {
    if (!lessonId) return;
    (async () => {
      const res = await apiGet(`/lessons/${lessonId}/content`);
      setData(res);
    })();
  }, [lessonId]);

  const lesson = data?.lesson;
  const vocab = data?.vocabulary || [];
  const grammar = data?.grammar_points || [];
  const stories = data?.micro_stories || [];
  const dialogues = data?.dialogues || [];
  const culture = data?.culture_notes || [];
  const domains = data?.domains || [];

  const title = lesson?.title || `Lesson ${lessonId}`;

  function textOf(v: any) {
    if (!v) return "";
    return prefs.script === "traditional" ? v.traditional || v.simplified : v.simplified || v.traditional;
  }

  const quizLink = useMemo(() => {
    if (!lesson?.id) return "/practice";
    return `/practice?lesson=${lesson.id}&autostart=1&count=20`;
  }, [lesson?.id]);

  if (!data) {
    return (
      <div className="grid gap-4">
        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft text-slate-600">Đang tải...</div>
      </div>
    );
  }

  return (
    <div className="grid gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2 text-sm text-slate-600">
            <Link href="/roadmap" className="hover:underline">Lộ trình</Link>
            <span>•</span>
            <Link href={`/lessons/${lesson.id}`} className="hover:underline">Xem chi tiết</Link>
          </div>
          <h2 className="mt-2 text-2xl font-semibold">{title}</h2>
          <div className="mt-1 text-sm text-slate-600">HSK {lesson.hsk_level} • Bài {lesson.order_num} • Lesson ID {lesson.id}</div>

          {domains.length ? (
            <div className="mt-3 flex flex-wrap gap-2">
              {domains.map((d: any) => (
                <Link key={d.code} href={`/vocab/domain/${encodeURIComponent(d.code)}`} className="rounded-full bg-slate-100 px-3 py-1 text-sm text-slate-700 hover:bg-slate-200">
                  {d.name_vi}
                </Link>
              ))}
            </div>
          ) : null}
        </div>

        <div className="flex flex-wrap gap-2">
          <Link href={quizLink} className="rounded-full bg-slate-900 px-4 py-2 text-sm text-white shadow-soft">
            Bắt đầu Quiz
          </Link>
          <Link href={`/practice?mode=srs&autostart=1&count=20`} className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm shadow-soft">
            Ôn 100% SRS
          </Link>
        </div>
      </div>

      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-4 shadow-soft">
        <div className="flex flex-wrap items-center gap-2">
          {STEPS.map((name, i) => (
            <button
              key={name}
              onClick={() => setStep(i)}
              className={`rounded-full px-4 py-2 text-sm border ${
                step === i ? "bg-slate-900 text-white border-slate-900" : "bg-white border-slate-200 hover:bg-slate-50"
              }`}
            >
              {i + 1}. {name}
            </button>
          ))}
          <div className="ml-auto flex flex-wrap items-center gap-2">
            <button
              onClick={() => setPrefs((p) => ({ ...p, showPinyin: !p.showPinyin }))}
              className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm hover:bg-slate-50"
            >
              {prefs.showPinyin ? "Ẩn pinyin" : "Hiện pinyin"}
            </button>
            <select
              value={prefs.script}
              onChange={(e) => {
                const next = { ...prefs, script: e.target.value as any };
                setPrefs(next);
                try { localStorage.setItem(KEY, JSON.stringify(next)); } catch {}
              }}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
            >
              <option value="simplified">Giản thể</option>
              <option value="traditional">Phồn thể</option>
            </select>
          </div>
        </div>
      </div>

      {step === 0 ? (
        <VocabStudyClient
          items={vocab}
          title="Từ vựng"
          subtitle="Gợi ý: chuyển sang Flashcard để SRS chấm điểm Again/Good/Easy."
        />
      ) : null}

      {step === 1 ? (
        <section className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <h3 className="text-lg font-semibold">Ngữ pháp trong bài</h3>
          <div className="mt-4 grid gap-3">
            {grammar.length ? (
              grammar.map((g: any) => (
                <div key={g.id} className="rounded-2xl border border-slate-200 bg-white p-4">
                  <div className="flex items-center justify-between gap-3">
                    <div className="font-semibold">{g.name_vi}</div>
                    <div className="text-xs text-slate-500">{g.code}</div>
                  </div>
                  {g.pattern ? <div className="mt-2 font-mono text-sm">{g.pattern}</div> : null}
                  {g.explanation_vi ? <div className="mt-2 text-sm text-slate-700">{g.explanation_vi}</div> : null}
                </div>
              ))
            ) : (
              <div className="text-sm text-slate-600">Chưa có ngữ pháp cho bài này.</div>
            )}
          </div>
        </section>
      ) : null}

      

      {step === 2 ? (
        <section className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h3 className="text-lg font-semibold">Hội thoại (câu thật)</h3>
              <p className="text-sm text-slate-600">
                Hội thoại giúp bạn phản xạ “đời thực”. Các câu này cũng được dùng làm nguồn cho dạng bài sắp xếp câu &amp; grammar fill-blank.
              </p>
            </div>
            <Link href={quizLink} className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm shadow-soft hover:bg-slate-50">
              Làm quiz ngay →
            </Link>
          </div>

          <div className="mt-4 grid gap-3">
            {dialogues.length ? (
              dialogues.map((d: any) => (
                <div key={d.conversation?.id || Math.random()} className="rounded-2xl border border-slate-200 bg-white p-4">
                  <div className="font-semibold">{d.conversation?.title || "Hội thoại"}</div>
                  {d.conversation?.description ? <div className="mt-1 text-sm text-slate-600">{d.conversation.description}</div> : null}

                  <div className="mt-3 grid gap-2">
                    {(d.lines || []).map((ln: any) => (
                      <div key={ln.id} className="flex gap-3">
                        <div className="w-8 shrink-0 rounded-full bg-slate-100 text-center text-xs font-semibold leading-8 text-slate-700">
                          {ln.speaker || "•"}
                        </div>
                        <div className="flex-1">
                          <div className="text-sm leading-6">{ln.chinese_text}</div>
                          {prefs.showPinyin && ln.pinyin ? <div className="text-sm text-slate-600">{ln.pinyin}</div> : null}
                          {ln.vietnamese_text ? <div className="text-sm text-slate-700">{ln.vietnamese_text}</div> : null}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))
            ) : (
              <div className="text-sm text-slate-600">Chưa có hội thoại cho bài này.</div>
            )}
          </div>
        </section>
      ) : null}

{step === 3 ? (
        <section className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h3 className="text-lg font-semibold">Micro-story</h3>
              <p className="text-sm text-slate-600">Đọc “đầu vào dễ hiểu”: chỉ dùng từ/grammar đã học trong bài.</p>
            </div>
            <Link href={quizLink} className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm shadow-soft hover:bg-slate-50">
              Làm quiz ngay →
            </Link>
          </div>

          <div className="mt-4 grid gap-3">
            {stories.length ? (
              stories.map((s: any) => (
                <div key={s.id} className="rounded-2xl border border-slate-200 bg-white p-4">
                  <div className="font-semibold">{s.title_vi}</div>
                  <div className="mt-2 whitespace-pre-wrap text-sm leading-6">{s.chinese_text}</div>
                  {prefs.showPinyin && s.pinyin ? (
                    <div className="mt-2 whitespace-pre-wrap text-sm text-slate-600">{s.pinyin}</div>
                  ) : null}
                  {s.vietnamese_text ? (
                    <div className="mt-2 whitespace-pre-wrap text-sm text-slate-700">{s.vietnamese_text}</div>
                  ) : null}
                  {s.audio_url ? <audio controls src={s.audio_url} className="mt-3 w-full" /> : null}
                </div>
              ))
            ) : (
              <div className="text-sm text-slate-600">Chưa có micro-story cho bài này.</div>
            )}
          </div>
        </section>
      ) : null}

      {step === 4 ? (
        <section className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <h3 className="text-lg font-semibold">Ghi chú văn hoá (culture)</h3>
          <div className="mt-4 grid gap-3">
            {culture.length ? (
              culture.map((c: any) => (
                <div key={c.id} className="rounded-2xl border border-slate-200 bg-white p-4">
                  <div className="font-semibold">{c.title_vi}</div>
                  {c.chinese_example ? <div className="mt-2 text-sm">{c.chinese_example}</div> : null}
                  {prefs.showPinyin && c.pinyin_example ? <div className="mt-1 text-sm text-slate-600">{c.pinyin_example}</div> : null}
                  {c.vietnamese_note ? <div className="mt-2 text-sm text-slate-700 whitespace-pre-wrap">{c.vietnamese_note}</div> : null}
                </div>
              ))
            ) : (
              <div className="text-sm text-slate-600">Chưa có culture note cho bài này.</div>
            )}
          </div>
        </section>
      ) : null}

      {step === 5 ? (
        <section className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <h3 className="text-lg font-semibold">Quiz (trái tim của hệ)</h3>
          <p className="mt-1 text-sm text-slate-600">
            Quiz sẽ tự sinh theo template configs + grammar/vocab hiện có, và có thể trộn SRS theo % trong Settings.
          </p>

          <div className="mt-4 flex flex-wrap gap-3">
            <Link href={quizLink} className="rounded-full bg-slate-900 px-5 py-3 text-sm text-white shadow-soft">
              Làm quiz bài này (mix SRS theo Settings)
            </Link>
            <Link href={`/practice?mode=srs&autostart=1&count=25`} className="rounded-full border border-slate-200 bg-white px-5 py-3 text-sm shadow-soft hover:bg-slate-50">
              Ôn 100% SRS (due)
            </Link>
            <Link href={`/practice?mode=weakness&autostart=1&count=25`} className="rounded-full border border-slate-200 bg-white px-5 py-3 text-sm shadow-soft hover:bg-slate-50">
              Ôn điểm yếu (weakness)
            </Link>
          </div>

          <div className="mt-6 grid gap-3 md:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-4">
              <div className="font-semibold">Gợi ý “siêu hiệu quả”</div>
              <div className="mt-2 text-sm text-slate-600">
                Làm quiz ngay sau khi đọc micro-story sẽ tăng tốc phản xạ và giảm “học vẹt”.
              </div>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4">
              <div className="font-semibold">Nếu muốn “cày nhanh”</div>
              <div className="mt-2 text-sm text-slate-600">
                Trong Settings, đặt SRS mix 0–10% khi học bài mới, và ôn 100% SRS ở cuối ngày.
              </div>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4">
              <div className="font-semibold">Nếu muốn “nhớ cực lâu”</div>
              <div className="mt-2 text-sm text-slate-600">
                Đặt SRS mix 40–60% khi học bài mới + giữ streak. Não sẽ “khắc” kiến thức rất sâu.
              </div>
            </div>
          </div>
        </section>
      ) : null}

      <div className="flex items-center justify-between text-sm text-slate-600">
        <button
          onClick={() => setStep((s) => Math.max(0, s - 1))}
          className="hover:underline"
        >
          ← Bước trước
        </button>
        <button
          onClick={() => setStep((s) => Math.min(STEPS.length - 1, s + 1))}
          className="hover:underline"
        >
          Bước tiếp →
        </button>
      </div>
    </div>
  );
}
