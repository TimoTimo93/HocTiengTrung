import AchievementsClient from "./AchievementsClient";

export default function AchievementsPage() {
  return (
    <div className="grid gap-6">
      <div>
        <h2 className="text-2xl font-semibold">Thành tựu</h2>
        <p className="text-slate-600">
          Mở khóa thành tựu, nhận XP thưởng, và tăng động lực học tập.
        </p>
      </div>
      <AchievementsClient />
    </div>
  );
}
