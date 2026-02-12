import { apiGet } from "@/lib/api";
import Link from "next/link";

type Skill = {
  id: number;
  skill_num: number;
  skill_type: string;
  lesson_id: number | null;
  title: string;
  description: string;
  quiz_template_id: number | null;
};

export default async function UnitPage({ params }: { params: { unitId: string } }) {
  const skills = await apiGet<Skill[]>(`/units/${params.unitId}/skills`);

  return (
    <div className="grid gap-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-semibold">Unit {params.unitId}</h2>
          <p className="text-slate-600">Chọn skill để học bài hoặc làm checkpoint.</p>
        </div>
        <Link href="/roadmap" className="text-sm text-slate-600 hover:underline">
          ← Lộ trình
        </Link>
      </div>

      <div className="grid gap-3">
        {skills.map((s) => (
          <div key={s.id} className="rounded-3xl border border-slate-200/70 bg-white/70 p-5 shadow-soft">
            <div className="flex items-center justify-between">
              <div className="font-semibold">
                Skill {s.skill_num} • {s.title}
              </div>
              <div className="text-xs text-slate-500">{s.skill_type}</div>
            </div>
            <div className="mt-2 text-sm text-slate-600">{s.description || "—"}</div>

            <div className="mt-4 flex flex-wrap gap-2">
              {s.lesson_id ? (
                <>
                  <Link
                    href={`/learn/${s.lesson_id}`}
                    className="rounded-full bg-slate-900 px-4 py-2 text-sm text-white shadow-soft"
                  >
                    Vào bài học
                  </Link>
                  <Link
                    href={`/lessons/${s.lesson_id}`}
                    className="rounded-full bg-white px-4 py-2 text-sm text-slate-900 shadow-soft border border-slate-200"
                  >
                    Xem chi tiết
                  </Link>
                  <Link
                    href={`/practice?lesson=${s.lesson_id}&autostart=1&count=20`}
                    className="rounded-full bg-white px-4 py-2 text-sm text-slate-900 shadow-soft border border-slate-200"
                  >
                    Luyện tập
                  </Link>
                </>
              ) : (
                <Link
                  href={`/practice?unit=${params.unitId}`}
                  className="rounded-full bg-slate-900 px-4 py-2 text-sm text-white shadow-soft"
                >
                  Làm checkpoint
                </Link>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
