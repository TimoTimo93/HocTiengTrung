import { apiGet } from "@/lib/api";
import Link from "next/link";

type Course = {
  id: number;
  code: string;
  name: string;
  description: string;
  hsk_level: number;
  total_units: number;
  total_skills: number;
};

export default async function RoadmapPage() {
  const courses = await apiGet<Course[]>("/courses");

  return (
    <div className="grid gap-6">
      <div className="flex items-end justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold">Lộ trình HSK 1–9</h2>
          <p className="text-slate-600">Chọn cấp độ để xem skill tree (unit → skills → lessons).</p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {courses.map((c) => (
          <Link
            key={c.code}
            href={`/roadmap/${c.code}`}
            className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft hover:bg-white"
          >
            <div className="flex items-center justify-between">
              <div className="text-lg font-semibold">{c.name}</div>
              <div className="rounded-full bg-slate-900 px-3 py-1 text-xs text-white">HSK {c.hsk_level}</div>
            </div>
            <div className="mt-2 text-sm text-slate-600">{c.description}</div>
            <div className="mt-4 flex gap-2 text-sm text-slate-600">
              <span className="rounded-full bg-slate-100 px-3 py-1">Units: {c.total_units}</span>
              <span className="rounded-full bg-slate-100 px-3 py-1">Skills: {c.total_skills}</span>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
