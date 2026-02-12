"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { apiGet, apiPost } from "@/lib/api";

export default function HomeDashboard() {
  const [stats, setStats] = useState<any>(null);
  const [rec, setRec] = useState<any>(null);
  const [daily, setDaily] = useState<any>(null);

  useEffect(() => {
    (async () => {
      try { setStats(await apiGet("/stats/me")); } catch {}
      try { setRec(await apiGet("/recommendations/me")); } catch {}
      try { setDaily(await apiGet("/challenges/today")); } catch {}
    })();
  }, []);

  const due = stats?.due_reviews ?? rec?.due_count ?? 0;
  const xp = rec?.user?.total_xp ?? stats?.user?.total_xp ?? 0;
  const streak = rec?.user?.streak_days ?? stats?.user?.streak_days ?? 0;
  const level = rec?.user?.current_level ?? stats?.user?.current_level ?? 1;

  return (
    <section className="grid gap-4 md:grid-cols-3">
      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <div className="text-sm text-slate-600">Hồ sơ</div>
        <div className="mt-2 text-2xl font-semibold">HSK {level}</div>
        <div className="mt-2 text-sm text-slate-700">
          XP: <b>{xp}</b> · Streak: <b>{streak}</b> ngày
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <Link href="/daily" className="rounded-full bg-slate-900 px-4 py-2 text-sm text-white shadow-soft hover:opacity-95">
            Daily
          </Link>
          <Link href="/placement" className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm hover:bg-slate-50">
            Kiểm tra lại
          </Link>
        </div>
      </div>

      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <div className="text-sm text-slate-600">Ôn tập hôm nay</div>
        <div className="mt-2 text-2xl font-semibold">{due}</div>
        <div className="mt-2 text-sm text-slate-700">mục đến hạn (SRS).</div>
        <div className="mt-4">
          <Link href="/practice" className="rounded-full bg-slate-900 px-4 py-2 text-sm text-white shadow-soft hover:opacity-95">
            Luyện ngay
          </Link>
        </div>
      </div>

      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <div className="text-sm text-slate-600">Daily Challenge</div>
        <div className="mt-2 text-xl font-semibold">{daily?.challenge?.challenge_name ?? "—"}</div>
        <div className="mt-2 text-sm text-slate-700">
          {daily?.user_daily?.completed ? "✅ Đã hoàn thành" : "Chưa hoàn thành"} · Thưởng: <b>{daily?.challenge?.xp_reward ?? "—"}</b> XP
        </div>
        <div className="mt-4">
          <Link href="/daily" className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm hover:bg-slate-50">
            Mở Daily
          </Link>
        </div>
      </div>

      {rec?.actions?.length ? (
        <div className="md:col-span-3 rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="text-sm text-slate-600">Gợi ý thông minh</div>
          <div className="mt-3 grid gap-3 md:grid-cols-3">
            {rec.actions.slice(0, 3).map((a: any, i: number) => (
              <div key={i} className="rounded-2xl border border-slate-200 bg-white p-4">
                <div className="text-base font-semibold">{a.title}</div>
                <div className="mt-1 text-sm text-slate-600">{a.subtitle}</div>
                <div className="mt-3">
                  <Link href={a.type === "srs_review" ? "/practice" : "/practice"} className="text-sm text-slate-900 hover:underline">
                    Đi tới →
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}
