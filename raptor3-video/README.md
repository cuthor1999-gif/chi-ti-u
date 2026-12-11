# Raptor 3: video dọc 9:16, 25 giây

Video mô phỏng cách động cơ Raptor 3 của SpaceX hoạt động, dành cho TikTok, Reels và Shorts.
Mọi thứ được tạo bằng code: hình vẽ bằng Canvas 2D, âm thanh tổng hợp bằng Python.
Không dùng ảnh, footage hay nhạc có sẵn.

**Thành phẩm:** [`out/raptor3_9x16_25s.mp4`](out/raptor3_9x16_25s.mp4) (1080×1920, 30 fps, H.264 + AAC 256 kb/s, −14 LUFS).

**Lời thoại:** [`loi-thoai/loi-thoai.md`](loi-thoai/loi-thoai.md) (kịch bản và cách thêm giọng đọc),
[`loi-thoai/loi-thoai.srt`](loi-thoai/loi-thoai.srt) (11 câu có mốc thời gian), và
[`out/raptor3_9x16_25s_cho-long-tieng.mp4`](out/raptor3_9x16_25s_cho-long-tieng.mp4): bản đã hạ nền ở những đoạn có lời,
để thêm giọng đọc vào.

## Kịch bản

| Thời gian | Nội dung |
|---|---|
| 0–3 s | **Hook**: động cơ đánh lửa, "Chỉ nặng 1,5 tấn, nhưng đẩy được 280 tấn" |
| 3–6 s | Quét X-quang: "RAPTOR 3, động cơ đốt tầng toàn dòng" |
| 6–10 s | 01 Bơm turbo hút oxy lỏng (−183 °C) và mêtan lỏng (−162 °C) |
| 10–14 s | 02 Hai buồng đốt sơ bộ (giàu oxy, giàu mêtan) quay tuabin: full-flow |
| 14–18 s | 03 Buồng đốt chính: trên 3.000 °C, trên 300 bar, đánh lửa |
| 18–21,5 s | 04 Ba thế hệ Raptor: 185 → 230 → 280 tấn, 2.080 → 1.525 kg |
| 21,5–25 s | 33 Raptor 3 trên tầng đẩy Super Heavy: khoảng 9.240 tấn |

## Render lại trên macOS

```bash
brew install ffmpeg node python
cd raptor3-video
npm install                      # font + Playwright
npx playwright install chromium
pip3 install numpy scipy

npm run audio     # out/audio.wav, out/audio.m4a
npm run render    # out/raptor3_9x16_25s.mp4 (1–2 phút)
```

- **Xem trước:** chạy `python3 -m http.server 8000` trong thư mục `raptor3-video`, rồi mở
  `http://localhost:8000/src/index.html`. Phím Space hoặc bấm chuột để phát/dừng, phím ←/→ để tua 1 giây.
  Thêm `?t=12.5` vào URL để dừng ở giây 12,5.
- **Ảnh tĩnh để kiểm tra:** `node render.mjs --stills 2.7,16.8` ghi ra `out/stills/`.
- **Chỉ sửa âm thanh hoặc lời thoại:** `npm run audio && node render.mjs --mux-only` (không render lại hình).

## Cấu trúc

- `src/scene.js`: toàn bộ phần hình. Hàm `render(t)` vẽ khung hình tại giây `t`, chỉ phụ thuộc vào `t`,
  nên lần render nào cũng cho cùng kết quả. File gồm camera keyframe, dòng nhiên liệu, bơm, buồng đốt
  và luồng phụt có "kim cương sốc".
- `audio.py`: tiếng động cơ, hiệu ứng, nhạc nền 120 BPM. Phần master đưa âm lượng về −14 LUFS, đỉnh khoảng −2 dBTP.
  Nếu có `loi-thoai/loi-thoai.srt`, file này tạo thêm bản nền hạ âm lượng đúng những đoạn có lời.
- `render.mjs`: Playwright chụp từng khung hình (3 luồng song song), ffmpeg ghép thành MP4.

## Số liệu

Lực đẩy 280 tấn (ở mực nước biển) và khối lượng 1.525 kg lấy theo thông số SpaceX công bố tháng 8/2024.
Raptor 1 và Raptor 2 lấy từ cùng nguồn. Áp suất buồng đốt ghi "trên 300 bar" vì mức khoảng 350 bar
mới là kết quả thử nghiệm năm 2023. Tổng 9.240 tấn là phép tính 33 × 280 tấn.
Hình minh hoạ đã được đơn giản hoá, không phải bản vẽ kỹ thuật.
