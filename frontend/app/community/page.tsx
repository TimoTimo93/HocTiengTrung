import { apiGet } from "@/lib/api";
import CommunityClient from "./CommunityClient";

type Leader = {
  user_id: number;
  username: string;
  full_name: string;
  xp: number;
  total_words: number;
  longest_streak: number;
};

type Comment = {
  id: number;
  username: string;
  content: string;
  created_at: string;
  lesson_id: number | null;
  vocabulary_id: number | null;
  likes: number;
};

export default async function CommunityPage() {
  const leadersWeekly = await apiGet<Leader[]>("/community/leaderboard?period=weekly&limit=20");
  const leadersMonthly = await apiGet<Leader[]>("/community/leaderboard?period=monthly&limit=20");
  const leadersYearly = await apiGet<Leader[]>("/community/leaderboard?period=yearly&limit=20");
  const leadersTotal = await apiGet<Leader[]>("/community/leaderboard?period=total&limit=20");
  const comments = await apiGet<Comment[]>("/community/comments/recent?limit=20");

  return (
    <div className="grid gap-6">
      <div>
        <h2 className="text-2xl font-semibold">Cộng đồng</h2>
        <p className="text-slate-600">Bảng xếp hạng + feed thảo luận (comments gắn theo lesson/vocab).</p>
      </div>

      <section className="grid gap-4 md:grid-cols-2">
        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <h3 className="text-lg font-semibold">Leaderboard</h3>
          <div className="mt-2 grid grid-cols-2 gap-2 text-xs">
            <a className="rounded-full bg-slate-900 text-white px-3 py-1 text-center" href="#lb-week">Tuần</a>
            <a className="rounded-full bg-white/70 border border-slate-200 px-3 py-1 text-center" href="#lb-month">Tháng</a>
            <a className="rounded-full bg-white/70 border border-slate-200 px-3 py-1 text-center" href="#lb-year">Năm</a>
            <a className="rounded-full bg-white/70 border border-slate-200 px-3 py-1 text-center" href="#lb-total">Tổng</a>
          </div>
          <div id="lb-week" className="mt-4 overflow-auto">
            <table className="w-full text-sm">
              <thead className="text-slate-500">
                <tr>
                  <th className="text-left py-2">#</th>
                  <th className="text-left py-2">User</th>
                  <th className="text-right py-2">XP</th>
                </tr>
              </thead>
              <tbody>
                {leadersWeekly.map((l, i) => (
                  <tr key={l.user_id} className="border-t border-slate-200/70">
                    <td className="py-2">{i + 1}</td>
                    <td className="py-2">{l.full_name || l.username || `User ${l.user_id}`}</td>
                    <td className="py-2 text-right font-medium">{l.xp}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          
          <div id="lb-month" className="mt-8">
            <h4 className="font-semibold text-sm">Top tháng (30 ngày)</h4>
            <div className="mt-3 overflow-auto">
              <table className="w-full text-sm">
                <thead className="text-slate-500">
                  <tr>
                    <th className="text-left py-2">#</th>
                    <th className="text-left py-2">User</th>
                    <th className="text-right py-2">XP</th>
                  </tr>
                </thead>
                <tbody>
                  {leadersMonthly.map((l, i) => (
                    <tr key={l.user_id} className="border-t border-slate-200/70">
                      <td className="py-2">{i + 1}</td>
                      <td className="py-2">{l.full_name || l.username || `User ${l.user_id}`}</td>
                      <td className="py-2 text-right font-medium">{l.xp}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div id="lb-year" className="mt-8">
            <h4 className="font-semibold text-sm">Top năm (365 ngày)</h4>
            <div className="mt-3 overflow-auto">
              <table className="w-full text-sm">
                <thead className="text-slate-500">
                  <tr>
                    <th className="text-left py-2">#</th>
                    <th className="text-left py-2">User</th>
                    <th className="text-right py-2">XP</th>
                  </tr>
                </thead>
                <tbody>
                  {leadersYearly.map((l, i) => (
                    <tr key={l.user_id} className="border-t border-slate-200/70">
                      <td className="py-2">{i + 1}</td>
                      <td className="py-2">{l.full_name || l.username || `User ${l.user_id}`}</td>
                      <td className="py-2 text-right font-medium">{l.xp}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div id="lb-total" className="mt-8">
            <h4 className="font-semibold text-sm">Top tổng</h4>
            <div className="mt-3 overflow-auto">
              <table className="w-full text-sm">
                <thead className="text-slate-500">
                  <tr>
                    <th className="text-left py-2">#</th>
                    <th className="text-left py-2">User</th>
                    <th className="text-right py-2">XP</th>
                  </tr>
                </thead>
                <tbody>
                  {leadersTotal.map((l, i) => (
                    <tr key={l.user_id} className="border-t border-slate-200/70">
                      <td className="py-2">{i + 1}</td>
                      <td className="py-2">{l.full_name || l.username || `User ${l.user_id}`}</td>
                      <td className="py-2 text-right font-medium">{l.xp}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

        </div>

        <CommunityClient initialComments={comments as any} />
      </section>
    </div>
  );
}
