# Điều gì xảy ra khi bạn rơi vào hố đen? — Video hoạt hình khoa học 2D

Video 30 giây, dọc 9:16 (1080 × 1920, 30 FPS), tiếng Việt 100%, giọng thuyết minh **Adam**, dựng hoàn toàn bằng **HTML5 Canvas 2D + JavaScript** (không mô hình 3D, không ảnh tĩnh). Sẵn sàng đăng **YouTube Shorts** và **TikTok**.

## Sản phẩm

| File | Nội dung |
|---|---|
| `output/ho-den-30s-1080x1920.mp4` | Video hoàn chỉnh (H.264 High + AAC 48 kHz, -14 LUFS, faststart) |
| `output/phu-de.srt` | Phụ đề theo cụm — đúng như chữ hiện trên video |
| `output/phu-de-theo-cau.srt` | Phụ đề theo câu — dùng để tải lên làm phụ đề (CC) trên YouTube |
| `output/timeline.json` | Mốc thời gian từng cảnh, từng câu, từng cụm phụ đề (đo từ giọng đọc thật) |
| `output/bao-cao-kiem-tra.md` | Báo cáo tự kiểm tra (định dạng, thời lượng, âm thanh, phụ đề…) |
| `assets/audio/adam/s01–s10.wav` | 10 câu thuyết minh giọng Adam gốc từ API (+ file `.json` thông số) |
| `assets/audio/narration.wav` | File thuyết minh hoàn chỉnh đã ghép, đúng 30 giây |
| `assets/audio/music.wav`, `sfx.wav`, `mix.wav` | Nhạc nền, hiệu ứng, bản trộn cuối |
| `web/` | Mã nguồn hoạt hình (HTML, CSS, JS) + font Be Vietnam Pro (OFL) |
| `scripts/` | Quy trình tạo giọng, dựng timeline, xuất video, kiểm tra |

## Giọng thuyết minh Adam

- Dịch vụ: **SaydiVoice** (`https://voice.saydi.ai/api`), endpoint `POST /v1/audio/speech`, giọng **`vi-adam`** (tiếng Việt, nam), model `tts-1-hd`, tốc độ **1.0**.
- API key đọc từ biến môi trường **`SAYDI_API_KEY`** (hoặc file `.env` trong thư mục này). Key **không** nằm trong mã nguồn; `.env` đã nằm trong `.gitignore`.
- Không tự đổi giọng: mỗi câu được kiểm tra header `X-OV-Voice` của máy chủ; nếu khác `vi-adam`, script dừng và báo lỗi.
- Mỗi câu được nhận dạng lại bằng `POST /voice/transcribe` để chắc chắn phát âm đúng lời (lần tạo này: cả 10 câu khớp 100%).
- Tốc độ đọc: tổng lời nói ≈ 25,8 giây nên giữ tốc độ tự nhiên 1.0; timeline co giãn khoảng nghỉ giữa các câu để lời đọc kết thúc lúc 28,7 giây, không ép đọc nhanh.

## Chạy trên MacBook

```bash
# 1. Công cụ (một lần)
brew install node ffmpeg
cd video-ho-den
npm install
npx playwright install chromium

# 2. Khoá API (một lần) — tạo file .env, KHÔNG commit file này
echo 'SAYDI_API_KEY=sv_live_...' > .env

# 3. Toàn bộ quy trình: giọng Adam → timeline → render → kiểm tra
npm run build
```

Từng bước riêng:

| Lệnh | Việc làm |
|---|---|
| `npm run tts` | Tạo giọng Adam cho từng câu (bỏ qua câu đã có, không tốn thêm ký tự) và nhận dạng lại để kiểm tra |
| `npm run timeline` | Đo thời lượng thật từng câu → ghép `narration.wav`, tính mốc cảnh + phụ đề |
| `npm run preview` | Mở http://127.0.0.1:5173 để xem trước hoạt hình có tiếng, tua được |
| `npm run snapshot -- 5 12.5 20` | Chụp khung hình tại các giây chỉ định vào `output/check/` |
| `npm run render` | Xuất MP4 (thêm `-- --audio-only` để chỉ trộn lại tiếng, giữ nguyên hình) |
| `npm run qa` | Kiểm tra video và ghi báo cáo |

Muốn sửa lời: đổi `script.json` → `npm run build`. Hình ảnh, phụ đề và hiệu ứng âm thanh tự căn theo thời lượng lời đọc mới. Nếu lời quá dài cho 30 giây, `timeline` sẽ dừng và gợi ý tốc độ đọc cần dùng (`npm run tts -- --speed=1.05`).

## Quy trình kỹ thuật

1. **Giọng đọc trước** — `tts.mjs` gọi API cho 10 câu, lưu WAV gốc.
2. **Timeline từ âm thanh thật** — `timeline.mjs` đo năng lượng âm để tìm điểm bắt đầu/kết thúc lời và chỗ ngắt dấu phẩy, xếp câu, ghép file thuyết minh hoàn chỉnh, rồi chia phụ đề theo cụm (bám vào chỗ ngắt thật).
3. **Hoạt hình** — `web/js/scenes.js` vẽ mỗi khung hình là hàm thuần của thời gian `t` (ngẫu nhiên có hạt giống), nên render song song cho kết quả giống hệt nhau; mọi chuyển động bám theo các mốc trong `cues.js`, vốn tính từ timeline lời đọc.
4. **Âm thanh nền** — `audio.js` tổng hợp nhạc (Rê thứ: pad, arpeggio, nhịp tim) và hiệu ứng (vút, nổ trầm, quét, "dịch chuyển đỏ"…) bằng Web Audio, đặt đúng các mốc hình ảnh.
5. **Xuất & trộn** — `render.mjs`: Chromium không giao diện vẽ 900 khung → ffmpeg H.264; giọng Adam được EQ/nén nhẹ, nhạc nền + hiệu ứng thấp hơn giọng ~13–15 dB và tự "nhường" thêm khi có lời đọc (sidechain), chuẩn hoá -14 LUFS / -1,5 dBTP.
6. **Tự kiểm tra** — `qa.mjs`: định dạng, đúng 900 khung/30,00 s, không khung đen, không đứng hình, không mất tiếng, độ to, giọng có mặt ở từng câu, giọng nổi trên nền, phụ đề khớp chữ và thời gian, nhận dạng lại lời đọc từ bản trộn cuối.

## Kịch bản và lớp hình ảnh

| Cảnh | Thời gian thực | Hình ảnh chính |
|---|---|---|
| 1. Câu hook | 0,00–3,79 s | Cận cảnh phi hành gia → zoom out lộ hố đen khổng lồ, đĩa bồi tụ cam đỏ, bắt đầu bị hút |
| 2. Lực hấp dẫn | 3,79–8,80 s | Máy quay bám theo; sao nền bị thấu kính hấp dẫn bẻ cong; lưới không-thời gian lõm; tia sáng uốn quanh hố đen |
| 3. Kéo giãn | 8,80–16,66 s | Vạch quét chuyển sang sơ đồ: mũi tên lực yếu/mạnh, đường chỉ dẫn "chênh lệch lực hấp dẫn", thân kéo dài ×2, bị ép hai bên, "≈ sợi mì" |
| 4. Chân trời sự kiện | 16,66–22,60 s | Zoom xuyên vào hố đen chiếm gần trọn màn hình; vòng chân trời; phi hành gia vượt qua; ánh sáng bên trong bị kéo ngược lại; tối dần |
| 5. Kết thúc | 22,60–30,00 s | Chia đôi: người ở xa thấy bạn mờ dần, đỏ dần (thời gian như chậm lại) / bạn vượt qua; hợp nhất, lặn vào bóng tối, kéo ra toàn cảnh hố đen |

Chiều sâu nhiều lớp: nền + tinh vân (thị sai chậm) → hàng nghìn ngôi sao có thấu kính hấp dẫn → hố đen, phi hành gia → bụi vũ trụ tiền cảnh (thị sai nhanh) → viền tối, hạt phim → chữ.

## Ghi chú khoa học

- **Thấu kính hấp dẫn**: vị trí ảnh sao theo phương trình thấu kính điểm, θ = (β ± √(β² + 4θE²)) / 2, kèm độ phóng đại và kéo dài theo phương tiếp tuyến.
- **Tia sáng**: tích phân quỹ đạo photon trong không-thời gian Schwarzschild (tương đương phương trình Binet u″ + u = 3Mu²); tia có tham số va chạm b < 3√3·M ≈ 5,2M bị nuốt, đúng như vật lý.
- **Đĩa bồi tụ**: khí bên trong quay nhanh hơn (Kepler, ω ∝ r^-1,5), phía tiến lại sáng hơn (Doppler), ảnh mặt sau đĩa bị bẻ cong thành vòng ôm quanh bóng tối.
- **Kéo giãn kiểu mì ống** do lực thủy triều (chênh lệch lực hấp dẫn giữa đầu và chân); **dịch chuyển đỏ hấp dẫn** và giãn nở thời gian khiến người ở xa thấy bạn chậm dần, đỏ dần, mờ dần.

## Đăng lên mạng xã hội

- **TikTok / YouTube Shorts**: tải thẳng file MP4. Chữ quan trọng nằm trong vùng an toàn (tiêu đề y ≈ 250–420 px, phụ đề y ≈ 1350–1520 px), tránh các nút ở mép phải và chú thích ở đáy.
- **YouTube**: có thể tải thêm `output/phu-de-theo-cau.srt` làm phụ đề tiếng Việt.
