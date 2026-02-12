import { apiGet } from "@/lib/api";
import Link from "next/link";

type LessonContent = {
  lesson: any;
  domains: any[];
  vocabulary: any[];
  grammar_points: any[];
  micro_stories: any[];
  culture_notes: any[];
};

export default async function LessonPage({ params }: { params: { lessonId: string } }) {
  const data = await apiGet<LessonContent>(`/lessons/${params.lessonId}/content`);

  return (
    <div className="grid gap-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold">{data.lesson.title}</h2>
          <div className="mt-1 text-sm text-slate-600">
            HSK {data.lesson.hsk_level} • Lesson ID {data.lesson.id}
          </div>
          {data.domains?.length ? (
            <div className="mt-3 flex flex-wrap gap-2">
              {data.domains.map((d) => (
                <span key={d.code} className="rounded-full bg-slate-100 px-3 py-1 text-sm text-slate-700">
                  {d.name_vi} ({d.code})
                </span>
              ))}
            </div>
          ) : null}
        </div>

        <div className="flex flex-wrap gap-2">
          <Link href="/roadmap" className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm shadow-soft">
            ← Lộ trình
          </Link>
          <Link href={`/learn/${data.lesson.id}`} className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm shadow-soft">
            Học bài (Player)
          </Link>
          <Link href={`/practice?lesson=${data.lesson.id}&autostart=1&count=20`} className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm shadow-soft">
            Luyện tập bài này
          </Link>
        </div>
      </div>

      <section className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <h3 className="text-lg font-semibold">Từ vựng</h3>
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {data.vocabulary.slice(0, 40).map((v) => (
            <div key={v.id} className="rounded-2xl border border-slate-200 bg-white p-4">
              <div className="flex items-center justify-between">
                <div className="text-xl font-semibold">{v.simplified}</div>
                <div className="text-xs text-slate-500">HSK {data.lesson.hsk_level}</div>
              </div>
              <div className="text-sm text-slate-600">{v.pinyin}</div>
              <div className="mt-1 text-sm">{v.vietnamese_meaning}</div>
              <div className="mt-2 flex gap-2">
                {v.audio_url ? (
                  <audio controls src={v.audio_url} className="w-full" />
                ) : (
                  <div className="text-xs text-slate-400">Chưa có audio</div>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
        <h3 className="text-lg font-semibold">Ngữ pháp</h3>
        <div className="mt-4 grid gap-3">
          {data.grammar_points.map((g) => (
            <div key={g.id} className="rounded-2xl border border-slate-200 bg-white p-4">
              <div className="flex items-center justify-between">
                <div className="font-semibold">{g.name_vi}</div>
                <div className="text-xs text-slate-500">{g.code}</div>
              </div>
              {g.pattern ? <div className="mt-2 font-mono text-sm">{g.pattern}</div> : null}
              {g.explanation_vi ? <div className="mt-2 text-sm text-slate-700">{g.explanation_vi}</div> : null}
            </div>
          ))}
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-2">
        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <h3 className="text-lg font-semibold">Micro-story</h3>
          <div className="mt-4 grid gap-3">
            {data.micro_stories.length ? (
              data.micro_stories.map((s) => (
                <div key={s.id} className="rounded-2xl border border-slate-200 bg-white p-4">
                  <div className="font-semibold">{s.title_vi}</div>
                  <div className="mt-2 whitespace-pre-wrap text-sm">{s.chinese_text}</div>
                  {s.vietnamese_text ? (
                    <div className="mt-2 whitespace-pre-wrap text-sm text-slate-600">{s.vietnamese_text}</div>
                  ) : null}
                </div>
              ))
            ) : (
              <div className="text-sm text-slate-600">Chưa có micro-story cho bài này.</div>
            )}
          </div>
        </div>

        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
          <h3 className="text-lg font-semibold">Culture notes</h3>
          <div className="mt-4 grid gap-3">
            {data.culture_notes.length ? (
              data.culture_notes.map((c) => (
                <div key={c.id} className="rounded-2xl border border-slate-200 bg-white p-4">
                  <div className="font-semibold">{c.title_vi}</div>
                  {c.chinese_example ? <div className="mt-2 text-sm">{c.chinese_example}</div> : null}
                  {c.vietnamese_note ? <div className="mt-2 text-sm text-slate-600">{c.vietnamese_note}</div> : null}
                </div>
              ))
            ) : (
              <div className="text-sm text-slate-600">Chưa có culture note cho bài này.</div>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
