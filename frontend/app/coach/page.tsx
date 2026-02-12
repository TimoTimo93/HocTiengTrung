\
"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { apiGet } from "@/lib/api";

function pct(done: number, total: number) {
  if (!total) return 0;
  return Math.max(0, Math.min(100, Math.round((done / total) * 100)));
}

export default function CoachPage() {
  const [data, setData] = useState<any>(null);
  const [rec, setRec] = useState<any>(null);

  useEffect(() => {
    (async () => {
      try { setData(await apiGet("/coach/me")); } catch {}
      try { setRec(await apiGet("/recommendations/me")); } catch {}
    })();
  }, []);

  const schedule = data?.schedule_today;
  const planned = {
    words: Number(schedule?.planned_words ?? 0),
    lessons: Number(schedule?.planned_lessons ?? 0),
    reviews: Number(schedule?.planned_review_items ?? 0),
  };
  const done = {
    words: Number(schedule?.completed_words ?? 0),
    lessons: Number(schedule?.completed_lessons ?? 0),
    reviews: Number(schedule?.completed_review_items ?? 0),
  };

  const topDomains = (data?.top_domains || []).slice(0, 6);
  const weakVocab = (data?.weak_vocab || []).slice(0, 10);
  const weakGrammar = (data?.weak_grammar || []).slice(0, 10);
  const dueCount = Number(data?.due_count ?? rec?.due_count ?? 0);

  const quickActions = useMemo(() => {
    const a: any[] = [];
    a.push({ href: "/practice?mode=srs&autostart=1&count=20", t: "Ôn SRS 100%", d: "Ôn đúng thứ đến hạn (review-only)." });
    a.push({ href: "/practice?mode=weakness&autostart=1&count=20", t: "Weakness Trainer", d: "Đánh thẳng vào điểm bạn hay sai." });
    if (topDomains?.[0]?.id) a.push({ href: `/practice?mode=domain&domainId=${topDomains[0].id}&autostart=1&count=20`, t: `Chuyên ngành: ${topDomains[0].name_vi}`, d: "Luyện theo ngành bạn đang yếu." });
    if (weakGrammar?.[0]?.hsk_band) a.push({ href: `/practice?mode=grammar&band=${encodeURIComponent(String(weakGrammar[0].hsk_band))}&autostart=1&count=20`, t: `Ngữ pháp HSK ${weakGrammar[0].hsk_band}`, d: "Drill fill-blank/ngữ cảnh thật." });
    return a.slice(0, 4);
  }, [topDomains, weakGrammar]);

  return (
    <div className="grid gap-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold">Coach</h2>
          <p className="text-slate-600">
            “Bảng điều khiển não bộ”: biết hôm nay nên làm gì để tiến nhanh nhất (SRS + điểm yếu + chuyên ngành).
          </p>
        </div>
        <Link href="/practice" className="rounded-full bg-slate-900 px-4 py-2 text-sm text-white shadow-soft hover:opacity-95">
          Luyện ngay
        </Link>
      </div>

      <section className="grid gap-4 md:grid-cols-3">
        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="text-sm text-slate-600">SRS đến hạn</div>
          <div className="mt-2 text-3xl font-semibold">{dueCount}</div>
          <div className="mt-2 text-sm text-slate-600">mục đang chờ bạn ôn.</div>
          <div className="mt-4 flex flex-wrap gap-2">
            <Link href="/practice?mode=srs&autostart=1&count=20" className="rounded-full bg-slate-900 px-4 py-2 text-sm text-white shadow-soft">
              Ôn 20 câu
            </Link>
            <Link href="/practice?mode=srs&autostart=1&count=50" className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm hover:bg-slate-50">
              Ôn 50 câu
            </Link>
          </div>
        </div>

        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="text-sm text-slate-600">Kế hoạch hôm nay</div>
          <div className="mt-4 grid gap-3 text-sm">
            <div className="rounded-2xl border border-slate-200 bg-white p-3">
              <div className="flex items-center justify-between">
                <span>Từ mới</span>
                <span className="text-slate-600">{done.words}/{planned.words}</span>
              </div>
              <div className="mt-2 h-2 rounded-full bg-slate-100">
                <div className="h-2 rounded-full bg-slate-900" style={{ width: `${pct(done.words, planned.words)}%` }} />
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-3">
              <div className="flex items-center justify-between">
                <span>Bài học</span>
                <span className="text-slate-600">{done.lessons}/{planned.lessons}</span>
              </div>
              <div className="mt-2 h-2 rounded-full bg-slate-100">
                <div className="h-2 rounded-full bg-slate-900" style={{ width: `${pct(done.lessons, planned.lessons)}%` }} />
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-3">
              <div className="flex items-center justify-between">
                <span>Ôn tập</span>
                <span className="text-slate-600">{done.reviews}/{planned.reviews}</span>
              </div>
              <div className="mt-2 h-2 rounded-full bg-slate-100">
                <div className="h-2 rounded-full bg-slate-900" style={{ width: `${pct(done.reviews, planned.reviews)}%` }} />
              </div>
            </div>
          </div>

          <div className="mt-4 text-xs text-slate-500">
            Tip: kế hoạch tự tạo dựa trên “Mục tiêu” nếu bạn đã đặt.
          </div>
        </div>

        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="text-sm text-slate-600">Quick actions</div>
          <div className="mt-3 grid gap-2">
            {quickActions.map((x) => (
              <Link key={x.href} href={x.href} className="rounded-2xl border border-slate-200 bg-white p-4 hover:bg-slate-50">
                <div className="font-semibold">{x.t}</div>
                <div className="mt-1 text-sm text-slate-600">{x.d}</div>
              </Link>
            ))}
          </div>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft md:col-span-2">
          <div className="flex items-center justify-between gap-3">
            <div>
              <div className="text-lg font-semibold">Điểm yếu từ vựng</div>
              <div className="text-sm text-slate-600">Top từ bạn sai nhiều nhất gần đây.</div>
            </div>
            <Link href="/practice?mode=weakness&autostart=1&count=20" className="text-sm text-slate-900 hover:underline">
              Luyện ngay →
            </Link>
          </div>

          <div className="mt-4 grid gap-2">
            {weakVocab.length ? (
              weakVocab.map((v: any) => (
                <div key={v.vocabulary_id} className="rounded-2xl border border-slate-200 bg-white p-3 flex items-center justify-between">
                  <div>
                    <div className="font-semibold">{v.simplified} <span className="text-sm text-slate-500">({v.pinyin})</span></div>
                    <div className="text-sm text-slate-600">{v.vietnamese_meaning}</div>
                  </div>
                  <div className="text-xs text-slate-500">×{v.c}</div>
                </div>
              ))
            ) : (
              <div className="text-sm text-slate-600">Chưa có dữ liệu lỗi — bạn đang học rất đều!</div>
            )}
          </div>
        </div>

        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="text-lg font-semibold">Ngữ pháp hay sai</div>
          <div className="text-sm text-slate-600">Drill dạng fill-blank theo ngữ cảnh thật.</div>

          <div className="mt-4 grid gap-2">
            {weakGrammar.length ? (
              weakGrammar.map((g: any) => (
                <div key={g.grammar_point_id} className="rounded-2xl border border-slate-200 bg-white p-3">
                  <div className="flex items-center justify-between">
                    <div className="font-semibold">{g.name_vi}</div>
                    <div className="text-xs text-slate-500">{g.code}</div>
                  </div>
                  {g.pattern ? <div className="mt-1 text-sm font-mono text-slate-700">{g.pattern}</div> : null}
                  <div className="mt-1 text-xs text-slate-500">×{g.c}</div>
                </div>
              ))
            ) : (
              <div className="text-sm text-slate-600">Chưa có dữ liệu lỗi ngữ pháp.</div>
            )}
          </div>
        </div>
      </section>

      <section className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <div className="flex items-center justify-between gap-3">
          <div>
            <div className="text-lg font-semibold">Chuyên ngành bạn hay vấp</div>
            <div className="text-sm text-slate-600">Gợi ý luyện theo ngành để “đi làm/đi đời sống thật” tự nhiên hơn.</div>
          </div>
          <Link href="/vocab" className="text-sm text-slate-900 hover:underline">
            Mở tab từ vựng →
          </Link>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {topDomains.length ? (
            topDomains.map((d: any) => (
              <Link
                key={d.id}
                href={`/practice?mode=domain&domainId=${d.id}&autostart=1&count=20`}
                className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm hover:bg-slate-50"
              >
                {d.name_vi} <span className="text-xs text-slate-500">×{d.c}</span>
              </Link>
            ))
          ) : (
            <div className="text-sm text-slate-600">Chưa có dữ liệu lỗi theo domain.</div>
          )}
        </div>
      </section>
    </div>
  );
}
