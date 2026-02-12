import { apiGet } from "@/lib/api";
import Link from "next/link";

type Unit = {
  id: number;
  unit_num: number;
  title: string;
  description: string;
  checkpoint_quiz_template_id: number | null;
};

export default async function CourseRoadmap({ params }: { params: { code: string } }) {
  const units = await apiGet<Unit[]>(`/courses/${params.code}/units`);

  return (
    <div className="grid gap-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-semibold">{params.code} • Skill tree</h2>
          <p className="text-slate-600">Mỗi Unit có các skill (lessons) và một checkpoint.</p>
        </div>
        <Link href="/roadmap" className="text-sm text-slate-600 hover:underline">
          ← Quay lại
        </Link>
      </div>

      <div className="grid gap-4">
        {units.map((u) => (
          <Link
            key={u.id}
            href={`/units/${u.id}`}
            className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft hover:bg-white"
          >
            <div className="flex items-center justify-between">
              <div className="font-semibold">
                Unit {u.unit_num}: {u.title}
              </div>
              <div className="text-xs text-slate-500">Unit ID: {u.id}</div>
            </div>
            {u.description ? <div className="mt-2 text-sm text-slate-600">{u.description}</div> : null}
          </Link>
        ))}
      </div>
    </div>
  );
}
