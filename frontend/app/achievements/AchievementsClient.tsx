"use client";

import { useEffect, useMemo, useState } from "react";
import { apiGet, apiPost } from "@/lib/api";

type Achievement = {
  id: number;
  code: string;
  name_vi: string;
  description_vi: string | null;
  xp_reward: number;
  earned_at: string | null;
  claimed: number | null;
  claimed_at: string | null;
};

export default function AchievementsClient() {
  const [items, setItems] = useState<Achievement[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setErr(null);
    try {
      const res = await apiGet<{ items: Achievement[] }>("/achievements/me");
      setItems(res.items || []);
    } catch (e: any) {
      setErr(e?.message || "Không tải được achievements");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  const earned = useMemo(() => items.filter((x) => !!x.earned_at), [items]);
  const unclaimed = useMemo(() => earned.filter((x) => !x.claimed), [earned]);

  async function claim(code: string) {
    setBusy(code);
    setErr(null);
    try {
      await apiPost("/achievements/claim", { code });
      await load();
    } catch (e: any) {
      setErr(e?.message || "Claim thất bại");
    } finally {
      setBusy(null);
    }
  }

  if (loading) {
    return <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">Đang tải…</div>;
  }
  return (
    <div className="grid gap-4">
      {err && (
        <div className="rounded-3xl border border-rose-200 bg-rose-50 p-4 text-rose-700">
          {err}
        </div>
      )}

      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-sm text-slate-500">Đã mở khóa</div>
            <div className="text-2xl font-semibold">{earned.length}/{items.length}</div>
          </div>
          <div>
            <div className="text-sm text-slate-500">Chưa nhận thưởng</div>
            <div className="text-2xl font-semibold">{unclaimed.length}</div>
          </div>
          <button
            onClick={load}
            className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm hover:bg-slate-50"
          >
            Refresh
          </button>
        </div>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        {items.map((a) => {
          const locked = !a.earned_at;
          const canClaim = !!a.earned_at && !a.claimed && (a.xp_reward || 0) > 0;
          return (
            <div
              key={a.code}
              className={`rounded-3xl border p-6 shadow-soft ${
                locked ? "border-slate-200/70 bg-white/50" : "border-emerald-200 bg-white/80"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="font-semibold">{a.name_vi}</div>
                  <div className="mt-1 text-sm text-slate-600">{a.description_vi}</div>
                </div>
                <div className="text-sm font-medium rounded-full px-3 py-1 border border-slate-200 bg-white">
                  +{a.xp_reward} XP
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between gap-3">
                <div className="text-xs text-slate-500">
                  {locked ? "Chưa mở khóa" : a.claimed ? "Đã nhận thưởng" : "Đã mở khóa"}
                </div>

                {canClaim ? (
                  <button
                    onClick={() => claim(a.code)}
                    disabled={busy === a.code}
                    className="rounded-full bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:opacity-95 disabled:opacity-50"
                  >
                    {busy === a.code ? "Đang nhận…" : "Nhận thưởng"}
                  </button>
                ) : (
                  <div />
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
