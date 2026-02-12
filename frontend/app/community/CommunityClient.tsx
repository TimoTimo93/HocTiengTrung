"use client";

import { useState } from "react";
import { apiPost } from "@/lib/api";

type Leader = {
  user_id: number;
  username: string;
  full_name: string;
  xp: number;
  total_words: number;
  longest_streak: number;
};

type Comment = {
  id: number;
  username: string;
  content: string;
  created_at: string;
  lesson_id: number | null;
  vocabulary_id: number | null;
  likes: number;
};

export default function CommunityClient({ initialComments }: { initialComments: Comment[] }) {
  const [comments, setComments] = useState<Comment[]>(initialComments || []);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit() {
    const content = text.trim();
    if (!content) return;
    setBusy(true);
    try {
      const res: any = await apiPost("/community/comments", { content });
      // optimistic: prepend
      setComments((xs) => [
        { id: res?.id || Math.random(), username: "Bạn", content, created_at: new Date().toISOString(), lesson_id: null, vocabulary_id: null, likes: 0 },
        ...xs,
      ]);
      setText("");
    } catch {}
    setBusy(false);
  }

  async function like(id: number) {
    try {
      await apiPost(`/community/comments/${id}/like`, {});
      setComments((xs) => xs.map((c) => (c.id === id ? { ...c, likes: (c.likes || 0) + 1 } : c)));
    } catch {}
  }

  return (
    <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft">
      <h3 className="text-lg font-semibold">Thảo luận</h3>

      <div className="mt-4 grid gap-2">
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Viết câu hỏi hoặc chia sẻ mẹo học..."
          className="min-h-[90px] rounded-2xl border border-slate-200 bg-white p-3 text-sm"
        />
        <div className="flex justify-end">
          <button
            disabled={busy}
            onClick={submit}
            className="rounded-full bg-slate-900 px-5 py-2 text-sm text-white shadow-soft hover:opacity-95 disabled:opacity-60"
          >
            Đăng
          </button>
        </div>
      </div>

      <div className="mt-6 grid gap-3">
        {comments.map((c) => (
          <div key={c.id} className="rounded-2xl border border-slate-200 bg-white p-4">
            <div className="flex items-center justify-between">
              <div className="font-medium">{c.username || "Ẩn danh"}</div>
              <div className="text-xs text-slate-500">{c.created_at}</div>
            </div>
            <div className="mt-2 text-sm text-slate-700 whitespace-pre-wrap">{c.content}</div>
            <div className="mt-2 flex items-center justify-between text-xs text-slate-500">
              <div>
                {c.lesson_id ? `Lesson ${c.lesson_id}` : ""} {c.vocabulary_id ? `• Vocab ${c.vocabulary_id}` : ""}
              </div>
              <button onClick={() => like(c.id)} className="hover:underline">
                👍 {c.likes || 0}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
