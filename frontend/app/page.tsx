import HomeDashboard from "@/components/HomeDashboard";
import Link from "next/link";

export default function HomePage() {
  return (
    <div className="grid gap-8">
      <section className="rounded-3xl border border-slate-200/70 bg-white/70 p-8 shadow-soft">
        <div className="grid gap-4 md:grid-cols-2 md:items-center">
          <div className="space-y-4">
            <h1 className="text-3xl font-semibold tracking-tight md:text-4xl">
              Học tiếng Trung miễn phí — lộ trình HSK 1–9, chuyên ngành, vui như game
            </h1>
            <p className="text-slate-600">
              Học theo “skill tree” kiểu Duolingo, có SRS thông minh, quiz tự sinh từ từ vựng/ngữ pháp,
              và nội dung văn hoá thực tế để nói tự nhiên như người bản xứ.
            </p>
            <div className="flex flex-wrap gap-2">
              <Link className="rounded-full bg-slate-900 px-5 py-2.5 text-white shadow-soft" href="/roadmap">
                Xem lộ trình
              </Link>
              <Link className="rounded-full bg-white px-5 py-2.5 text-slate-900 shadow-soft border border-slate-200" href="/dictionary">
                Tra từ nhanh
              </Link>
            </div>

            <div className="mt-6 grid grid-cols-3 gap-3 text-sm">
              <div className="rounded-2xl bg-white p-4 shadow-soft border border-slate-200/70">
                <div className="text-slate-500">HSK</div>
                <div className="text-xl font-semibold">1–9</div>
              </div>
              <div className="rounded-2xl bg-white p-4 shadow-soft border border-slate-200/70">
                <div className="text-slate-500">Quiz</div>
                <div className="text-xl font-semibold">Auto</div>
              </div>
              <div className="rounded-2xl bg-white p-4 shadow-soft border border-slate-200/70">
                <div className="text-slate-500">Ngành nghề</div>
                <div className="text-xl font-semibold">Domains</div>
              </div>
            </div>
          </div>

          <div className="rounded-3xl border border-slate-200/70 bg-gradient-to-br from-white to-slate-50 p-6 shadow-soft">
            <div className="grid gap-3">
              <div className="rounded-2xl bg-white p-4 border border-slate-200/70">
                <div className="text-xs text-slate-500">Hôm nay</div>
                <div className="font-semibold">Ôn SRS • 15 phút</div>
                <div className="text-sm text-slate-600">Từ bạn hay sai + cấu trúc ngữ pháp trọng tâm</div>
              </div>
              <div className="rounded-2xl bg-white p-4 border border-slate-200/70">
                <div className="text-xs text-slate-500">Bài tiếp theo</div>
                <div className="font-semibold">Unit 3 • Skill 2</div>
                <div className="text-sm text-slate-600">Nghe–chọn + grammar choice + đọc hiểu</div>
              </div>
              <div className="rounded-2xl bg-white p-4 border border-slate-200/70">
                <div className="text-xs text-slate-500">Thành tích</div>
                <div className="font-semibold">Streak 12 ngày 🔥</div>
                <div className="text-sm text-slate-600">Bạn đang vào top 20% tuần này</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <HomeDashboard />

      <section className="grid gap-4 md:grid-cols-3">
        {[
          { t: "Lộ trình khoa học", d: "HSK 1–9 chia unit/skill rõ ràng, có checkpoint để giữ nhịp." },
          { t: "Văn hoá đời thực", d: "Culture notes giúp tránh kiểu “sách vở” và nói tự nhiên." },
          { t: "Cá nhân hoá", d: "SRS + error profile: học đúng chỗ yếu, tiến bộ nhanh hơn." },
        ].map((x) => (
          <div key={x.t} className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
            <div className="text-lg font-semibold">{x.t}</div>
            <div className="mt-2 text-slate-600">{x.d}</div>
          </div>
        ))}
      </section>
    </div>
  );
}
