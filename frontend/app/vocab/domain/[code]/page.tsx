import { apiGet } from "@/lib/api";
import Link from "next/link";
import VocabStudyClient from "@/components/VocabStudyClient";

export default async function VocabDomain({ params }: { params: { code: string } }) {
  const items = await apiGet<any[]>(`/vocab/by-domain/${params.code}?limit=400`);

  return (
    <div className="grid gap-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-semibold">Từ vựng theo ngành: {params.code}</h2>
          <p className="text-slate-600">Danh sách lấy từ mapping vocab_domains.</p>
        </div>
        <Link href="/vocab" className="text-sm text-slate-600 hover:underline">
          ← Từ vựng
        </Link>
      </div>

      <VocabStudyClient items={items} />
    </div>
  );
}
