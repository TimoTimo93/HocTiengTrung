# Chinese HSK Platform

Chạy nhanh:
```bash
docker compose up --build
```
Frontend: http://localhost:3000  
API docs: http://localhost:8000/docs


### Chengyu
- API: /chengyu/search?q=...
- UI: /vocab/chengyu


## Kiến trúc (high-level)

```mermaid
flowchart LR
  U[User Browser] --> FE[Next.js Frontend]
  FE -->|REST| API[FastAPI Backend]
  API --> DB[(SQLite learning_data.db)]
  API -->|auto-generate| QE[Quiz Engine]
  QE --> DB
  API -->|SRS update| SRS[SRS Scheduler]
  SRS --> DB
  API -->|Gamification| G[XP / Streak / League]
  G --> DB
```

## Pages chính

- `/` Trang chủ + dashboard
- `/coach` Coach (SRS + điểm yếu + plan hôm nay)
- `/roadmap` Skill tree HSK 1–9 (course → unit → skill → lesson)
- `/lessons/:id` Nội dung bài (vocab + grammar + micro-story + culture)
- `/practice` Luyện tập (SRS / weakness / domain / grammar / checkpoint)
- `/vocab` Từ vựng (HSK / domain / topic / chengyu)
- `/dictionary` Từ điển
- `/community` Cộng đồng + leaderboard
- `/arena` Arena đấu rank
- `/achievements` Thành tích
- `/settings` Cài đặt (pinyin/script/TTS/sound/SRS mix)

## API quick map

- `/courses`, `/courses/{code}/units`, `/units/{id}/skills`
- `/lessons/{id}/content`
- `/quizzes/start`, `/quizzes/submit`
- `/practice/*` (weakness/domain/grammar)
- `/srs/due/me`, `/srs/grade/me`
- `/coach/me`
- `/community/*`, `/arena/*`, `/achievements/*`, `/stats/me`, `/settings/me`
