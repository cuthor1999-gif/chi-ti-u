# Sao neutron – xác sao siêu đặc của vũ trụ — Video hoạt hình khoa học 2D

Video 30 giây, dọc 9:16 (1080 × 1920, 30 FPS), tiếng Việt 100%, giọng thuyết minh **Adam**. Toàn bộ dựng bằng **HTML5 Canvas 2D + JavaScript**, không dùng mô hình 3D hay ảnh tĩnh. Sẵn sàng đăng **YouTube Shorts** và **TikTok**.

Dự án dùng lại quy trình của video hố đen (`../video-ho-den`): tạo giọng Adam trước, dựng timeline từ thời lượng thật, rồi render và tự kiểm tra.

## Sản phẩm

| File | Nội dung |
|---|---|
| `output/sao-neutron-30s-1080x1920.mp4` | Video hoàn chỉnh (H.264 High + AAC 48 kHz, -14 LUFS, faststart) |
| `output/phu-de.srt` | Phụ đề theo cụm, đúng như chữ hiện trên video |
| `output/phu-de-theo-cau.srt` | Phụ đề theo câu, dùng để tải lên làm phụ đề (CC) trên YouTube |
| `output/timeline.json` | Mốc thời gian từng cảnh, từng câu, từng cụm phụ đề (đo từ giọng đọc thật) |
| `output/bao-cao-kiem-tra.md` | Báo cáo tự kiểm tra (định dạng, thời lượng, âm thanh, phụ đề…) |
| `assets/audio/adam/s01–s09.wav` | 9 câu thuyết minh giọng Adam gốc từ API (+ file `.json` thông số) |
| `assets/audio/narration.wav` | File thuyết minh hoàn chỉnh đã ghép, đúng 30 giây |
| `assets/audio/music.wav`, `sfx.wav`, `mix.wav` | Nhạc nền, hiệu ứng, bản trộn cuối |
| `web/` | Mã nguồn hoạt hình (HTML, CSS, JS) + font Be Vietnam Pro (OFL) |
| `scripts/` | Quy trình tạo giọng, dựng timeline, xuất video, kiểm tra |

## Giọng thuyết minh Adam

- Dịch vụ: **SaydiVoice** (`https://voice.saydi.ai/api`), endpoint `POST /v1/audio/speech`, giọng **`vi-adam`** (tiếng Việt, nam), model `tts-1-hd`, tốc độ **1.0**.
- API key đọc từ biến môi trường **`SAYDI_API_KEY`** (hoặc file `.env` trong thư mục này). Key **không** nằm trong mã nguồn; `.env` đã có trong `.gitignore`.
- Không tự đổi giọng: script kiểm tra header `X-OV-Voice` của từng câu; nếu khác `vi-adam` thì dừng và báo lỗi.
- **Cách đọc thuật ngữ** (`script.json` → `pronounce`): phụ đề hiển thị chữ gốc, còn giọng Adam nhận chữ đọc tiếng Việt:
  - "neutron" được đọc là "nơ-tron".
  - "20 km" được đọc là "hai mươi ki-lô-mét".
- Mỗi câu được nhận dạng lại bằng `POST /voice/transcribe` để kiểm tra phát âm. Lần tạo này cả 9 câu khớp 100%, tổng 503 ký tự.
- Tốc độ đọc: tổng lời nói ≈ 25,3 giây nên giữ tốc độ tự nhiên 1.0. Khoảng nghỉ giữa các câu được giãn nhẹ (×1,06) để lời đọc kết thúc ở giây 28,7.

## Chạy trên MacBook

```bash
# 1. Công cụ (một lần)
brew install node ffmpeg
cd video-sao-neutron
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
| `npm run tts` | Tạo giọng Adam cho từng câu (câu đã có thì bỏ qua, không tốn thêm ký tự) và nhận dạng lại để kiểm tra |
| `npm run timeline` | Đo thời lượng thật từng câu → ghép `narration.wav`, tính mốc cảnh và phụ đề |
| `npm run preview` | Mở http://127.0.0.1:5173 để xem trước hoạt hình có tiếng, tua được |
| `npm run snapshot -- 5 12.5 20` | Chụp khung hình tại các giây chỉ định vào `output/check/` |
| `npm run render` | Xuất MP4 (thêm `-- --audio-only` để chỉ trộn lại tiếng, giữ nguyên hình) |
| `npm run qa` | Kiểm tra video và ghi báo cáo |

Muốn sửa lời: đổi `script.json` rồi chạy `npm run build`. Hình ảnh, phụ đề và hiệu ứng âm thanh tự căn theo thời lượng lời đọc mới.

## Kịch bản và hình ảnh

| Cảnh | Thời gian thực | Lời thuyết minh | Hình ảnh chính |
|---|---|---|---|
| 1. Hook | 0,00–4,83 s | "Khi một ngôi sao khổng lồ phát nổ, lõi của nó sụp đổ. Thứ còn lại là một sao neutron." | Sao siêu khổng lồ đỏ sôi sục, co lại rồi nổ thành siêu tân tinh. Máy quay lao vào lõi đang sụp đổ (mũi tên ép vào), lõi nảy lại thành sao neutron giữa tinh vân tàn dư kiểu Tinh vân Con Cua |
| 2. Kích thước | 4,83–8,58 s | "Nó nặng hơn Mặt Trời, nhưng chỉ rộng khoảng 20 km." | Sao neutron bay lên đĩa cân, Mặt Trời rơi xuống đĩa kia, cân nghiêng hẳn về sao neutron. Sau đó sao phóng to sau đường chân trời thành phố về đêm, có thước "≈ 20 km" |
| 3. Mật độ | 8,58–15,18 s | "Lực hấp dẫn ép nguyên tử chặt đến mức chúng biến thành neutron. Chỉ một khối bằng viên đường cũng nặng tới một tỷ tấn!" | Vạch quét chuyển sang bản vẽ khoa học. Nguyên tử bị ép, electron xoáy vào proton thành neutron (p + e → n + neutrino), "biển neutron". Khối cỡ viên đường rơi xuống cân làm mặt cân nứt, số chạy lên 1.000.000.000 tấn, ≈ một ngọn núi |
| 4. Sao xung | 15,18–22,09 s | "Nó có thể quay hàng trăm vòng mỗi giây, như một ngọn hải đăng vũ trụ. Từ trường có thể mạnh gấp hàng nghìn tỷ lần Trái Đất." | Zoom xuyên vào khối vật chất ra sao xung. Hai chùm sóng quét như hải đăng, mỗi lần hướng vào người xem là một chớp sáng và một tiếng "tích". Có bộ đếm 716 vòng/giây và đồ thị nhịp tín hiệu. Đường sức từ lưỡng cực sáng rực, tia điện, so sánh ×1.000.000.000.000 với Trái Đất |
| 5. Kết thúc | 22,09–30,00 s | "Khi hai sao neutron va chạm, chúng tạo ra vàng và bạch kim. Biết đâu, vàng trên tay bạn đến từ một vụ va chạm như thế!" | Chớp sáng chuyển cảnh. Hai sao neutron xoắn ốc vào nhau, phát sóng hấp dẫn hai nhánh xoắn và bị biến dạng thủy triều, rồi va chạm thành kilonova. Thẻ nguyên tố Au 79 / Pt 78 bật ra. Bụi vàng bay về tạo thành nhẫn vàng 3D, kèm đường đi "từ trước cả khi Trái Đất ra đời" và tiêu đề "VÀNG ĐẾN TỪ CÁC VÌ SAO!" |

Chiều sâu nhiều lớp, từ xa đến gần:

1. Nền và tinh vân (thị sai chậm).
2. Hàng nghìn ngôi sao.
3. Vật thể chính.
4. Bụi vũ trụ tiền cảnh (thị sai nhanh).
5. Viền tối và hạt phim.
6. Chữ.

## Quy trình kỹ thuật

1. **Giọng đọc trước**: `tts.mjs` gọi API cho 9 câu (có từ điển cách đọc) và lưu WAV gốc.
2. **Timeline từ âm thanh thật**: `timeline.mjs` đo năng lượng âm để tìm điểm bắt đầu, kết thúc và chỗ ngắt dấu phẩy, rồi xếp câu. Phụ đề chia theo cụm: bám vào chỗ ngắt thật, phần còn lại nội suy theo số âm tiết *đọc* (ví dụ "20 km" tính 5 âm tiết).
3. **Hoạt hình**: `web/js/scenes.js` vẽ mỗi khung hình là hàm thuần của thời gian `t` (số ngẫu nhiên có hạt giống), nên render song song vẫn cho kết quả giống hệt nhau. Mọi chuyển động bám theo các mốc trong `cues.js`, tính từ timeline lời đọc. Sao neutron (`neutronstar.js`) là quả cầu chiếu 3D → 2D, có bề mặt quay, mũ cực từ nóng, đường sức từ lưỡng cực có che khuất và chùm tia.
4. **Âm thanh nền**: `audio.js` tổng hợp nhạc bằng Web Audio. Nhạc đi từ Rê thứ bí ẩn sang Rê trưởng rực rỡ khi vàng ra đời. Hiệu ứng gồm tiếng nổ, tiếng hút vào, tiếng cân, tiếng nứt, bộ đếm, chuông kim loại… Riêng **nhịp "tích" của sao xung** và **tiếng "chirp" sóng hấp dẫn** được tính từ chính mô phỏng quay và mô phỏng quỹ đạo dùng cho hình.
5. **Xuất và trộn**: `render.mjs` cho Chromium không giao diện vẽ 900 khung rồi ffmpeg mã hoá H.264. Giọng Adam được lọc vỡ tiếng và EQ/nén nhẹ. Nhạc nền và hiệu ứng thấp hơn giọng khoảng 13–15 dB và tự "nhường" thêm khi có lời đọc (sidechain). Âm thanh chuẩn hoá -14 LUFS / -1,5 dBTP.
6. **Tự kiểm tra**: `qa.mjs` kiểm tra định dạng, đúng 900 khung / 30,00 s, không khung đen, không đứng hình, không mất tiếng, độ to, giọng có mặt ở từng câu và nổi trên nền. Phụ đề được đối chiếu chữ và thời gian, lời đọc được nhận dạng lại từ bản trộn cuối.

## Ghi chú khoa học

- **Hình thành**: sao neutron là lõi còn lại khi một ngôi sao nặng (khoảng 8–25 lần Mặt Trời) sụp đổ và nổ thành siêu tân tinh. Lõi co lại chỉ trong một phần giây rồi "nảy" lại, đẩy lớp vỏ ra ngoài.
- **Khối lượng và kích thước**: thường 1,1–2,3 lần khối lượng Mặt Trời (phổ biến ≈ 1,4), đường kính khoảng 20–25 km.
- **Mật độ**: trung bình ≈ 4 × 10¹⁷ kg/m³. Theo NASA, một khối cỡ viên đường nặng khoảng một tỷ tấn, tương đương một ngọn núi.
- **Vì sao gọi là "neutron"**: áp suất cực lớn ép electron vào proton (bắt electron): p + e⁻ → n + νₑ. Vật chất gần như chỉ còn neutron xếp sát nhau.
- **Sao xung**: chùm sóng vô tuyến phát ra từ hai cực từ. Vì trục từ lệch khỏi trục quay, chùm tia quét qua Trái Đất mỗi vòng quay như ngọn hải đăng (Jocelyn Bell Burnell phát hiện năm 1967). Sao xung nhanh nhất đã biết, PSR J1748−2446ad, quay **716 vòng/giây**.
  - Trong video, trục từ lệch α = 57°, trục quay nghiêng về người xem i = 33° (α + i = 90°), nên mỗi vòng có đúng một chớp sáng.
  - Hình đã quay chậm lại để mắt theo kịp; video có ghi chú điều này.
- **Từ trường**: thường 10⁸–10¹² gauss, sao từ (magnetar) tới 10¹⁵ gauss. Từ trường Trái Đất chỉ ≈ 0,25–0,65 gauss, nên mạnh hơn hàng nghìn tỷ lần.
- **Va chạm và vàng**:
  - Hai sao neutron mất năng lượng qua sóng hấp dẫn nên xoắn ốc vào nhau. Mô phỏng dùng a ∝ (1 − u)^¼ và ω ∝ a^−3/2, vì vậy tần số tăng vọt trước va chạm (tiếng "chirp").
  - Vụ va chạm GW170817 (2017) được quan sát cả bằng sóng hấp dẫn lẫn ánh sáng. Kilonova sau đó cho thấy dấu vết của nguyên tố nặng sinh ra từ quá trình bắt neutron nhanh (r-process), như vàng và bạch kim.
  - Vàng trên Trái Đất đã hình thành từ trước khi Hệ Mặt Trời ra đời.

## Đăng lên mạng xã hội

- **TikTok / YouTube Shorts**: tải thẳng file MP4. Chữ quan trọng nằm trong vùng an toàn (tiêu đề y ≈ 230–420 px, phụ đề y ≈ 1350–1520 px), tránh các nút ở mép phải và chú thích ở đáy.
- **YouTube**: có thể tải thêm `output/phu-de-theo-cau.srt` làm phụ đề tiếng Việt.
