"use client";

import { useEffect, useState } from "react";
import { apiGet, apiPut } from "@/lib/api";

type Prefs = {
  showPinyin: boolean;
  script: "simplified" | "traditional";
  ttsRate: number;
  voice: string;
  soundFx: boolean;
};

const KEY = "hsk_prefs_v1";

export default function SettingsPage() {
  const [prefs, setPrefs] = useState<Prefs>({
    showPinyin: true,
    script: "simplified",
    ttsRate: 1,
    voice: "default",
    soundFx: true,
  });
  const [srsMixRatio, setSrsMixRatio] = useState<number>(20);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);

  useEffect(() => {
    const raw = localStorage.getItem(KEY);
    if (raw) setPrefs(JSON.parse(raw));
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const load = () => {
      try {
        const vs = window.speechSynthesis?.getVoices?.() || [];
        setVoices(vs);
      } catch {}
    };
    load();
    // some browsers load voices async
    window.speechSynthesis?.addEventListener?.("voiceschanged", load);
    return () => window.speechSynthesis?.removeEventListener?.("voiceschanged", load);
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const remote: any = await apiGet(`/settings/me`);
        const merged: Prefs = {
          showPinyin: remote?.show_pinyin ?? prefs.showPinyin,
          script: (remote?.script || prefs.script) as any,
          ttsRate: Number(remote?.tts_rate ?? prefs.ttsRate),
          voice: remote?.voice || prefs.voice,
          soundFx: (remote?.sound_fx ?? prefs.soundFx) ? true : false,
        };
        setPrefs(merged);
        setSrsMixRatio(Math.round(((remote?.srs_mix_ratio ?? 0.2) as number) * 100));
      } catch {}
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    localStorage.setItem(KEY, JSON.stringify(prefs));
  }, [prefs, srsMixRatio]);

  useEffect(() => {
    const t = setTimeout(() => {
      apiPut(`/settings/me`, {
        show_pinyin: prefs.showPinyin,
        script: prefs.script,
        tts_rate: prefs.ttsRate,
        voice: prefs.voice,
        sound_fx: prefs.soundFx,
        srs_mix_ratio: srsMixRatio / 100.0,
      }).catch(() => {});
    }, 400);
    return () => clearTimeout(t);
  }, [prefs, srsMixRatio]);

  return (
    <div className="grid gap-6">
      <div>
        <h2 className="text-2xl font-semibold">Cài đặt</h2>
        <p className="text-slate-600">
          Các cài đặt UI/UX (ẩn hiện pinyin, giản thể/phồn thể, tốc độ đọc, hiệu ứng âm thanh). Đã sync vào DB (user_settings) theo tài khoản hiện tại (token).
        </p>
      </div>

      <div className="rounded-3xl border border-slate-200/70 bg-white/70 p-6 shadow-soft grid gap-4">
        <div className="flex items-center justify-between">
          <div>
            <div className="font-semibold">Ẩn/hiện Pinyin</div>
            <div className="text-sm text-slate-600">Giúp người mới học theo dõi dễ hơn.</div>
          </div>
          <input
            type="checkbox"
            checked={prefs.showPinyin}
            onChange={(e) => setPrefs({ ...prefs, showPinyin: e.target.checked })}
            className="h-5 w-5"
          />
        </div>

        <div className="flex items-center justify-between">
          <div>
            <div className="font-semibold">Giản thể / Phồn thể</div>
            <div className="text-sm text-slate-600">Chọn hệ chữ phù hợp (CN/Đài/HK).</div>
          </div>
          <select
            value={prefs.script}
            onChange={(e) => setPrefs({ ...prefs, script: e.target.value as any })}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
          >
            <option value="simplified">Giản thể</option>
            <option value="traditional">Phồn thể</option>
          </select>
        </div>

        <div className="flex items-center justify-between">
          <div>
            <div className="font-semibold">Tốc độ đọc (TTS)</div>
            <div className="text-sm text-slate-600">Tạm dùng WebSpeech API khi chưa có voice server-side.</div>
          </div>
          <input
            type="range"
            min="0.7"
            max="1.4"
            step="0.1"
            value={prefs.ttsRate}
            onChange={(e) => setPrefs({ ...prefs, ttsRate: Number(e.target.value) })}
          />
        </div>

        <div className="flex items-center justify-between">
          <div>
            <div className="font-semibold">Âm thanh đúng/sai</div>
            <div className="text-sm text-slate-600">Bật/tắt hiệu ứng khi làm bài.</div>
          </div>
          <input
            type="checkbox"
            checked={prefs.soundFx}
            onChange={(e) => setPrefs({ ...prefs, soundFx: e.target.checked })}
            className="h-5 w-5"
          />
        </div>

        <div className="flex items-center justify-between gap-4">
          <div>
            <div className="font-semibold">Giọng đọc (TTS)</div>
            <div className="text-sm text-slate-600">Chọn voice của trình duyệt (nếu có).</div>
          </div>
          <select
            value={prefs.voice}
            onChange={(e) => setPrefs({ ...prefs, voice: e.target.value })}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm w-72 max-w-full"
          >
            <option value="default">Mặc định</option>
            {voices.map((v) => (
              <option key={v.name} value={v.name}>
                {v.name} ({v.lang})
              </option>
            ))}
          </select>
        </div>

        <div className="grid gap-2">
          <div className="flex items-center justify-between gap-4">
            <div>
              <div className="font-semibold">SRS mix khi luyện bài mới</div>
              <div className="text-sm text-slate-600">
                % câu “ôn tập” được trộn vào quiz bài mới/checkpoint. Mặc định 20% (hiệu quả nhất cho “tiến + nhớ”).
              </div>
            </div>
            <div className="text-sm font-semibold">{srsMixRatio}%</div>
          </div>

          <input
            type="range"
            min="0"
            max="100"
            step="5"
            value={srsMixRatio}
            onChange={(e) => setSrsMixRatio(Number(e.target.value))}
          />

          <div className="flex flex-wrap gap-2">
            {[0, 20, 50, 100].map((x) => (
              <button
                key={x}
                onClick={() => setSrsMixRatio(x)}
                className={`rounded-full px-4 py-2 text-sm border ${
                  srsMixRatio === x ? "bg-slate-900 text-white border-slate-900" : "bg-white border-slate-200 hover:bg-slate-50"
                }`}
              >
                {x}%
              </button>
            ))}
          </div>

          <div className="text-xs text-slate-500">
            Vì sao không luôn 100%? Với bài mới, bạn vẫn cần “đầu vào mới” để tiến level; 20% giúp duy trì nhớ dài hạn mà không làm chậm tốc độ học.  
            Khi muốn ôn thuần, vào <b>Luyện tập → SRS Review</b> (100% ôn).
          </div>
        </div>
      </div>
    </div>
  );
}
