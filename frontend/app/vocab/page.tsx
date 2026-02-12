import { apiGet } from "@/lib/api";
import Link from "next/link";

type Domain = { id: number; code: string; name_vi: string; name_zh: string; description_vi: string };

export default async function VocabPage() {
  const domains = await apiGet<Domain[]>("/domains");
  const topics = await apiGet<{ category: string; count: number }[]>("/vocab/topics");

  return (
    <div className="grid gap-6">
      <div>
        <h2 className="text-2xl font-semibold">Từ vựng</h2>
        <p className="text-slate-600">
          Học theo HSK, theo chuyên ngành (domains), theo chủ đề (category), hoặc học thành ngữ (chengyu).
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="font-semibold">Theo HSK</div>
          <div className="mt-3 grid grid-cols-3 gap-2">
            {Array.from({ length: 9 }).map((_, i) => (
              <Link
                key={i + 1}
                href={`/vocab/hsk/${i + 1}`}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-center text-sm hover:bg-slate-50"
              >
                HSK {i + 1}
              </Link>
            ))}
          </div>
        </div>

        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="font-semibold">Theo chuyên ngành</div>
          <div className="mt-3 grid gap-2">
            {domains.slice(0, 10).map((d) => (
              <Link
                key={d.code}
                href={`/vocab/domain/${d.code}`}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm hover:bg-slate-50"
              >
                {d.name_vi}
                <span className="ml-2 text-xs text-slate-500">({d.code})</span>
              </Link>
            ))}
          </div>
          <div className="mt-3 text-xs text-slate-500">Tip: sau này có thể thêm bộ lọc “HSK7–9 theo ngành”.</div>
        </div>

        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <div className="font-semibold">Theo chủ đề (category)</div>
          <div className="mt-3 grid gap-2 max-h-64 overflow-auto pr-2">
            {topics.slice(0, 20).map((t) => (
              <Link
                key={t.category}
                href={`/vocab/topic/${encodeURIComponent(t.category)}`}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm hover:bg-slate-50 flex items-center justify-between"
              >
                <span>{t.category}</span>
                <span className="text-xs text-slate-500">{t.count}</span>
              </Link>
            ))}
          </div>
        </div>
      </div>


      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <div className="flex items-center justify-between">
          <div>
            <div className="font-semibold">Từ đã lưu (Deck cá nhân)</div>
            <div className="text-sm text-slate-600">Lưu từ bất kỳ ở tab từ vựng / từ điển rồi ôn lại tại đây.</div>
          </div>
          <Link href="/vocab/favorites" className="rounded-full bg-slate-900 px-4 py-2 text-sm text-white shadow-soft">
            Mở deck
          </Link>
        </div>
      </div>


      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <div className="flex items-center justify-between">
          <div>
            <div className="font-semibold">Thành ngữ / điển cố (chengyu)</div>
            <div className="text-sm text-slate-600">Tab “ca dao tục ngữ” tạm thời dùng kho thành ngữ Trung Quốc.</div>
          </div>
          <Link href="/vocab/chengyu" className="rounded-full bg-slate-900 px-4 py-2 text-sm text-white shadow-soft">
            Mở chengyu
          </Link>
        </div>
      </div>
    </div>
  );
}
