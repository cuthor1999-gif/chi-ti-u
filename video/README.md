# Video 2D: Động cơ 2 kỳ (9:16)

Hai bản, đều 1080×1920, 30 fps, H.264 + AAC, âm lượng chuẩn −14 LUFS:

- `out/dong-co-2-ky_9x16_thuyet-minh.mp4`: **có lời thuyết minh** tiếng Việt, khoảng 64 giây.
- `out/dong-co-2-ky_9x16.mp4`: bản gốc chỉ có nhạc và hiệu ứng, khoảng 55 giây.

## Kịch bản (mốc thời gian của bản gốc)

| Thời gian | Nội dung |
|---|---|
| 0–3 s | **HOOK**: "KHÔNG XU-PÁP · KHÔNG TRỤC CAM → NỔ MỖI VÒNG QUAY!", có tiếng nổ và tiếng rồ ga |
| 3–6 s | Tiêu đề: Động cơ 2 kỳ hoạt động thế nào? |
| 6–10 s | Cấu tạo: bugi, xi-lanh, pít-tông, thanh truyền, trục khuỷu, các-te |
| 10–15 s | 3 cửa (xả, quét, nạp) được pít-tông tự đóng/mở |
| 15–25 s | Kỳ 1, pít-tông đi xuống: đánh lửa, cháy nổ sinh công, mở cửa xả, quét khí |
| 25–35 s | Kỳ 2, pít-tông đi lên: nén hòa khí, các-te hút hòa khí mới, bugi đánh lửa |
| 35–41 s | Tóm lại: 2 kỳ = 1 vòng quay = 1 lần nổ (so với 4 kỳ) |
| 41–50 s | Ưu và nhược điểm |
| 50–55 s | Ứng dụng và lời kêu gọi lưu lại, chia sẻ |

## Lời thuyết minh (mốc thời gian của bản có giọng)

| Câu | Thời gian | Lời đọc |
|---|---|---|
| `hook1` | 0.0–0.6 s | Không xu páp, |
| `hook2` | 0.9–1.6 s | không trục cam, |
| `hook3` | 1.7–2.7 s | vẫn nổ mỗi vòng quay! |
| `title` | 3.2–4.9 s | Động cơ hai kỳ hoạt động thế nào? |
| `parts1` | 6.2–7.5 s | Cấu tạo đơn giản đến bất ngờ. |
| `parts2` | 8.7–11.9 s | Chỉ ba chi tiết chuyển động: pít tông, thanh truyền và trục khuỷu. |
| `ports1` | 12.1–15.1 s | Bí mật là ba cửa trên thành xi lanh: xả, quét và nạp. |
| `ports2` | 15.3–17.4 s | Pít tông chạy lên xuống, tự đóng mở các cửa. |
| `k1a` | 18.0–20.7 s | Kỳ một. Hòa khí đã được nén, bu gi bật tia lửa điện. |
| `k1b` | 21.3–23.9 s | Hòa khí cháy nổ, đẩy pít tông đi xuống, sinh công. |
| `k1c` | 24.0–26.3 s | Pít tông mở cửa xả, khí thải thoát ra ngoài. |
| `k1d` | 26.8–30.1 s | Cửa quét mở, hòa khí từ các te tràn lên, đẩy khí thải ra. |
| `k2a` | 30.2–33.3 s | Kỳ hai. Pít tông đi lên, đóng các cửa và nén hòa khí. |
| `k2b` | 33.7–36.4 s | Phía dưới, các te hút hòa khí mới vào qua cửa nạp. |
| `k2c` | 36.7–38.6 s | Bu gi lại đánh lửa, chu trình lặp lại! |
| `sum1` | 40.0–42.7 s | Tóm lại: hai kỳ, một vòng quay, một lần nổ. |
| `sum2` | 43.3–46.5 s | Bốn kỳ phải hai vòng mới nổ một lần, nên hai kỳ nổ nhiều gấp đôi! |
| `pros` | 46.8–49.5 s | Ưu điểm: nhẹ, gọn, ít chi tiết, lại rất bốc. |
| `cons` | 49.9–54.5 s | Nhược điểm: hao xăng vì hòa khí lọt ra ống xả, và nhiều khói do phải pha nhớt vào xăng. |
| `outro` | 55.4–58.6 s | Thường gặp ở xe máy đời cũ, máy cưa, máy cắt cỏ và xuồng máy. |
| `ask` | 59.2–60.7 s | Bạn từng chạy xe hai thì chưa? |
| `cta` | 61.4–62.7 s | Lưu lại và chia sẻ nhé! |

- Giọng đọc tạo bằng **espeak-ng** (giọng máy tiếng Việt, chạy offline nên nghe hơi "robot").
- Câu nào dài hơn khoảng trống thì hình chạy chậm lại trong đoạn đó (time-warp). Chỉ giãn trước
  tiếng nổ lớn thứ hai, nên từ đoạn tóm tắt về sau mỗi tiếng nổ của máy vẫn trùng phách nhạc 112 BPM.
  Đoạn kết được kéo dài cho đủ câu hỏi và lời kêu gọi.
- Khi có giọng, nhạc tự hạ 9 dB và hiệu ứng hạ 4,5 dB.
- **Thay bằng giọng thật**: thu từng câu thành một file (wav, m4a hoặc mp3), đặt tên theo cột "Câu"
  (ví dụ `k1a.m4a`), để chung một thư mục rồi chạy `VOICE_DIR=thư_mục ./build.sh`. Lịch và độ giãn
  hình sẽ tự tính lại theo độ dài từng câu.

## Dựng lại

```bash
./build.sh             # bản có lời thuyết minh
./build.sh --no-voice  # bản gốc chỉ có nhạc
```

- `src/anim.js`: toàn bộ hoạt hình (canvas 2D), gồm hình học động cơ, dòng khí, chữ và cảnh.
- `src/narration.py`: lời thuyết minh: tạo giọng, xếp lịch, tính time-warp (`build/timing.json`).
- `src/render.cjs`: render từng khung bằng Chromium (Playwright), mã hoá bằng ffmpeg.
- `src/audio.py`: tự tổng hợp nhạc nền, tiếng máy và hiệu ứng, khớp với `timeline.json`, rồi trộn giọng.
- `src/mux.py`: ghép hình với tiếng và chuẩn hoá âm lượng.
- Xem thử một khung: mở `src/index.html#t=17.8` trong trình duyệt (thời gian của bản gốc), hoặc
  `TIMING=build/timing.json node src/preview.cjs thư_mục_ra 20.5` (thời gian của bản có giọng).
