import { apiGet } from "@/lib/api";
import Link from "next/link";
import VocabStudyClient from "@/components/VocabStudyClient";

export default async function VocabTopic({ params }: { params: { topic: string } }) {
  const topic = decodeURIComponent(params.topic);
  const items = await apiGet<any[]>(`/vocab/topic/${encodeURIComponent(topic)}?limit=400`);

  return (
    <div className="grid gap-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-semibold">Từ vựng theo chủ đề: {topic}</h2>
          <p className="text-slate-600">Dựa trên trường vocabulary.category.</p>
        </div>
        <Link href="/vocab" className="text-sm text-slate-600 hover:underline">
          ← Từ vựng
        </Link>
      </div>

      <VocabStudyClient items={items} />
    </div>
  );
}
