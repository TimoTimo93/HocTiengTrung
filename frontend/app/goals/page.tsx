"use client";

import { useEffect, useState } from "react";
import { apiGet, apiPut } from "@/lib/api";

type Goal = {
  target_hsk_band: string;
  target_date: string | null;
  pace_words_per_day: number;
  pace_lessons_per_week: number;
  focus_domains: string[];
};

export default function GoalsPage() {
  const [goal, setGoal] = useState<Goal>({
    target_hsk_band: "HSK6",
    target_date: null,
    pace_words_per_day: 30,
    pace_lessons_per_week: 5,
    focus_domains: [],
  });
  const [plan, setPlan] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const res: any = await apiGet("/goals/me");
        if (res?.goal) {
          setGoal({
            target_hsk_band: res.goal.target_hsk_band || "HSK6",
            target_date: res.goal.target_date || null,
            pace_words_per_day: Number(res.goal.pace_words_per_day || 30),
            pace_lessons_per_week: Number(res.goal.pace_lessons_per_week || 5),
            focus_domains: res.goal.focus_domains || [],
          });
        }
      } catch {}
      try {
        const p: any = await apiGet("/goals/me/plan");
        setPlan(p?.plan || null);
      } catch {}
    })();
  }, []);

  async function save() {
    setBusy(true);
    try {
      const res: any = await apiPut("/goals/me", goal);
      if (res?.goal) {
        const p: any = await apiGet("/goals/me/plan");
        setPlan(p?.plan || null);
      }
    } catch {}
    setBusy(false);
  }

  return (
    <div className="grid gap-6">
      <div>
        <h2 className="text-2xl font-semibold">Mục tiêu học tập</h2>
        <p className="text-slate-600">
          Đặt mục tiêu HSK theo thời gian thực. Hệ thống sẽ gợi ý nhịp học mỗi ngày/tuần.
        </p>
      </div>

      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft grid gap-4">
        <div className="grid gap-2">
          <label className="text-sm text-slate-600">Mục tiêu</label>
          <select
            value={goal.target_hsk_band}
            onChange={(e) => setGoal((g) => ({ ...g, target_hsk_band: e.target.value }))}
            className="w-56 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
          >
            {["HSK1","HSK2","HSK3","HSK4","HSK5","HSK6","HSK7-9"].map((x) => (
              <option key={x} value={x}>{x}</option>
            ))}
          </select>
        </div>

        <div className="grid gap-2">
          <label className="text-sm text-slate-600">Ngày hoàn thành (tuỳ chọn)</label>
          <input
            type="date"
            value={goal.target_date || ""}
            onChange={(e) => setGoal((g) => ({ ...g, target_date: e.target.value || null }))}
            className="w-56 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
          />
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          <div className="grid gap-2">
            <label className="text-sm text-slate-600">Từ mới/ngày</label>
            <input
              type="number"
              min={5}
              max={200}
              value={goal.pace_words_per_day}
              onChange={(e) => setGoal((g) => ({ ...g, pace_words_per_day: Number(e.target.value) }))}
              className="w-40 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
            />
          </div>
          <div className="grid gap-2">
            <label className="text-sm text-slate-600">Bài/tuần</label>
            <input
              type="number"
              min={1}
              max={30}
              value={goal.pace_lessons_per_week}
              onChange={(e) => setGoal((g) => ({ ...g, pace_lessons_per_week: Number(e.target.value) }))}
              className="w-40 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
            />
          </div>
        </div>

        <button
          onClick={save}
          disabled={busy}
          className="w-fit rounded-full bg-slate-900 px-5 py-2.5 text-sm text-white shadow-soft hover:opacity-95 disabled:opacity-60"
        >
          {busy ? "Đang lưu..." : "Lưu mục tiêu"}
        </button>
      </div>

      {plan ? (
        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="font-semibold">Lộ trình động</div>
          <div className="mt-2 grid gap-2 text-sm text-slate-700">
            <div>Days left: <span className="tabular-nums">{plan.days_left}</span></div>
            <div>Từ mới/ngày: <span className="tabular-nums">{plan.suggested_words_per_day}</span></div>
            <div>Bài/tuần: <span className="tabular-nums">{plan.suggested_lessons_per_week}</span></div>
          </div>
          <div className="mt-3 text-sm text-slate-600">
            Nếu bạn nghỉ một ngày, chỉ cần tiếp tục — hệ thống sẽ bù bằng cách tăng nhẹ nhịp học trong những ngày tiếp theo (backend sẽ mở rộng ở bước tối ưu).
          </div>
        </div>
      ) : null}
    </div>
  );
}
