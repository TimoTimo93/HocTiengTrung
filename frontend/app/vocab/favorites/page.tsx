\
"use client";

import { useEffect, useState } from "react";
import { apiGet } from "@/lib/api";
import VocabStudyClient from "@/components/VocabStudyClient";

export default function FavoritesVocabPage() {
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const favs = await apiGet<any[]>("/vocab/favorites/me?limit=1000");
        setItems(favs || []);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) {
    return (
      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft text-slate-600">
        Đang tải...
      </div>
    );
  }

  if (!items.length) {
    return (
      <div className="grid gap-4">
        <div>
          <h2 className="text-2xl font-semibold">Từ đã lưu</h2>
          <p className="text-slate-600">Bạn chưa lưu từ nào. Hãy bấm ☆ ở tab từ vựng hoặc trong từ điển.</p>
        </div>
        <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft text-slate-600">
          Tip: khi học flashcard, bấm ☆ để xây “deck” riêng, sau đó ôn lại ở đây.
        </div>
      </div>
    );
  }

  return (
    <VocabStudyClient
      items={items}
      title="Từ đã lưu"
      subtitle="Deck cá nhân: bạn có thể học dạng lưới hoặc flashcard (SRS)."
    />
  );
}
