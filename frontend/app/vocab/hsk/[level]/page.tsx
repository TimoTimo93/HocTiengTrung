import { apiGet } from "@/lib/api";
import Link from "next/link";
import VocabStudyClient from "@/components/VocabStudyClient";

export default async function VocabHSK({ params }: { params: { level: string } }) {
  const level = Number(params.level);
  const items = await apiGet<any[]>(`/vocab/hsk/${level}?limit=400`);

  return (
    <div className="grid gap-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-semibold">Từ vựng HSK {level}</h2>
          <p className="text-slate-600">Học theo lưới hoặc flashcard (SRS).</p>
        </div>
        <Link href="/vocab" className="text-sm text-slate-600 hover:underline">
          ← Từ vựng
        </Link>
      </div>

      <VocabStudyClient items={items} />
    </div>
  );
}
