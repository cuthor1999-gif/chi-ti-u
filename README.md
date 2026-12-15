# TRẬN BẠCH ĐẰNG NĂM 938 — Cinematic Historical 3D Reconstruction (Blender)

Video lịch sử 3D dạng phim tài liệu, **30 giây · 9:16 · 1080×1920 · 30 fps · 900 frame**,
dựng hoàn toàn bằng code trong Blender 5.x (Cycles): địa hình mesh, sông & cửa biển, thủy triều,
rừng sú vẹt, chiến thuyền 3D, sương & khói volumetric, camera chuyển động, giọng đọc Adam.

> **Lưu ý lịch sử.** Địa hình, dòng sông và bãi cọc trong video là **mô phỏng minh họa** lấy cảm hứng
> từ vùng cửa sông Bạch Đằng, **không phải bản đồ địa hình chính xác của năm 938**. Vị trí chính xác
> trận địa cọc năm 938 **chưa được khảo cổ học xác định** (các bãi cọc đã phát hiện ở khu vực Quảng Yên,
> Quảng Ninh như Yên Giang, Đồng Má Ngựa, Đồng Vạn Muối chủ yếu được gắn với trận Bạch Đằng năm 1288).
> Video ghi rõ điều này
> trên màn hình ở cảnh 3 ("Mô phỏng minh họa — Vị trí chính xác của bãi cọc năm 938 chưa được khảo cổ
> học xác định") và ở cảnh mở đầu ("Mô phỏng minh họa 3D"). Không có hình ảnh thương tích hay bạo lực.

## Sản phẩm

| File | Nội dung |
|---|---|
| `battle_938.mp4` | Video cuối: H.264 High, 1080×1920, 30 fps, yuv420p + AAC 48 kHz stereo, ~-14 LUFS |
| `battle_938.blend` | Project Blender đầy đủ (nén), mở được bằng Blender 5.x |
| `battle_938.py` | Script dựng toàn bộ scene + render (chạy lại được từ đầu) |
| `voiceover.wav` | Giọng đọc Adam (5 câu, đã căn theo từng cảnh) |
| `voice.py` | Module tạo giọng đọc (SaydiVoice, giọng `vi-adam`) |
| `audio.py` | Nhạc nền sử thi + âm thanh môi trường (tổng hợp procedural), ducking theo giọng |
| `make_video.py` | Ghép frame + lớp chữ + âm thanh → MP4, kiểm tra thông số đầu ra |
| `audio/` | `mix.wav`, `music.wav`, `sfx.wav`, cache từng câu thoại, `voice_timing.json` |
| `assets/` | Font Noto Serif (SIL OFL); heightmap EXR cho shader nước được script tự sinh (đã đóng gói trong .blend) |

## Cấu trúc scene (collections)

`TERRAIN` · `RIVER` · `BOATS` · `ENVIRONMENT` · `LIGHTING` · `CAMERAS` · `PARTICLES` · `TEXT`

- **TERRAIN** – lưới địa hình không đều (~690 nghìn đỉnh, dày 8 m quanh trận địa, thưa dần ra xa) +
  Displace modifier + patch đáy sông chi tiết 1,5 m; vật liệu PBR (bùn, phù sa, cát, tán rừng, đá).
- **RIVER** – sông chính uốn khúc, nhánh đông/tây/bắc, lạch triều, cù lao & bãi bồi, cửa biển, đảo đá
  vôi ngoài khơi; mặt nước shader động (sóng nhiều tầng, màu theo độ sâu từ heightmap, bọt mép bờ,
  phản chiếu); **thủy triều** dâng ở cảnh 1–2 và rút mạnh ở cảnh 3–4; khối nước đục dưới mặt nước;
  **bãi cọc minh họa** (9 hàng, ~1.000 cọc nhọn bịt sắt, nghiêng về thượng nguồn).
- **BOATS** – 6 biến thể lâu thuyền Nam Hán (1–3 cột buồm cánh dơi có nẹp, lâu nhiều tầng, cờ),
  6 biến thể thuyền chiến Việt (mái chèo chuyển động bằng shape key, thuyền chỉ huy có trống);
  tổng 36 + 52 thuyền, vị trí/hướng ngẫu nhiên có kiểm soát, **bộ giải va chạm** làm mượt theo thời
  gian (không thuyền nào chồng lấn), thuyền mắc cọc nghiêng khi nước rút, vệt sóng đuôi thuyền.
- **ENVIRONMENT** – ~165 nghìn instance cây (sú vẹt, dừa nước, cây rừng, tre, lau sậy) bằng
  Geometry Nodes; sương sớm volumetric sát mặt sông; khí quyển xa (volume đồng nhất).
- **LIGHTING** – bầu trời vật lý (Multiple Scattering) + mặt trời thay đổi theo cảnh (bình minh →
  ban ngày → nắng chiều kết).
- **PARTICLES** – nước bắn ở mũi thuyền & chân cọc; 5 cột khói volumetric từ các lâu thuyền mắc cọc.
- **TEXT** – scene `TEXT_OVERLAY` riêng (chữ 3D phát sáng, bóng đổ mềm), render RGBA 1080×1920.

## Kịch bản & camera

| Cảnh | Thời gian | Frame | Camera | Nội dung |
|---|---|---|---|---|
| 1 | 0–5 s | 1–150 | `CAM_S1_AerialEstablishing` – bay từ cao xuống, zoom vào sông | Bình minh, sương, tiêu đề "BẠCH ĐẰNG – NĂM 938" |
| 2 | 5–11 s | 151–330 | `CAM_S2_FleetPanZoom` – toàn cảnh, lia ngang rồi zoom sát mặt nước | Đoàn thuyền Nam Hán vào cửa sông, thuyền nhỏ quân Ngô Quyền phía xa |
| 3 | 11–18 s | 331–540 | `CAM_S3_UnderwaterRise` – dưới nước nhìn lên, trồi qua mặt nước | Đáy sông, bãi cọc minh họa, nước rút, thuyền lớn mắc cọc |
| 4 | 18–26 s | 541–780 | `S4a_Orbit` → `S4b_LowTracking` → `S4c_TopDown` → `S4d_LowHero` | Triều xuống, hỗn loạn, khói, nước bắn; quân Ngô Quyền phản công |
| 5 | 26–30 s | 781–900 | `CAM_S5_PullBack` – bay lên, lùi ra toàn cảnh | Thuyền Nam Hán rút lui, nắng chiếu sông, "CHIẾN THẮNG BẠCH ĐẰNG 938 / NGÔ QUYỀN – MỞ RA KỶ NGUYÊN ĐỘC LẬP" |

Camera chuyển bằng timeline markers; mỗi camera có đường bay Hermite có easing, DOF, motion blur.
Cảnh 4 dùng cắt nhanh giữa góc rộng, sát mặt nước, trên cao — không dùng hiệu ứng chuyển cảnh.

## Giọng đọc (Adam)

- Dùng **cấu hình giọng Adam có sẵn** của dự án: SaydiVoice `https://voice.saydi.ai/api`, giọng
  `vi-adam` (nam trầm, F0 ~127 Hz). Không tạo khóa mới; khóa **không bao giờ được in ra** terminal/log.
- Khóa được lấy theo thứ tự: biến môi trường `SAYDI_API_KEY` (nếu có) → network secret của cloud
  environment dự án (proxy tự chèn header `Authorization`).
- `voice.py` tạo từng câu (cache trong `audio/voice/`), tự căn độ dài vào khung thời gian của cảnh
  (tham số `duration` của API + hiệu chỉnh), xử lý tiếng (EQ, nén, limiter), cắt lặng, ghép thành
  `voiceover.wav` 30 s. Đã kiểm tra bằng nhận dạng giọng nói: cả 5 câu đầy đủ, không câu nào bị cắt.

| Câu | Thời điểm |
|---|---|
| 1 | 0.26 → 5.52 s |
| 2 | 5.76 → 11.43 s |
| 3 | 11.68 → 18.15 s |
| 4 | 18.47 → 23.88 s |
| 5 | 24.21 → 29.77 s (bắt đầu sớm 1,8 s trước cảnh 5 để đọc trọn câu) |

## Âm thanh

`audio.py` tổng hợp toàn bộ (không dùng sample có bản quyền): pad dây D thứ → D trưởng ở cảnh kết,
ostinato dây & trống trận dồn dập ở cảnh 4, sáo trúc ngũ cung mở đầu/kết thúc, kèn đồng trầm; sóng,
gió, mái chèo, tiếng ù & bọt khí khi dưới nước (lọc thấp cả nhạc), gỗ kẽo kẹt/va cọc khi triều rút,
tiếng hò reo xa, lửa lách tách, whoosh nhẹ ở các cú cắt nhanh. Nhạc/SFX tự **duck** khi có lời
(−7,5 dB / −4 dB). `make_video.py` chuẩn hóa loudness 2 lượt về −14 LUFS, true peak −1,5 dBTP.

## Cách chạy

Yêu cầu: Blender 5.x **hoặc** Python 3.13 + `pip install bpy==5.3.1 numpy scipy`; `ffmpeg`.

```bash
# 1) Giọng đọc (đã có sẵn voiceover.wav; chỉ cần chạy lại khi đổi lời)
python3 voice.py
# 2) Dựng scene, lưu .blend, render lớp chữ + 900 frame (Cycles CPU)
python3 battle_938.py --quality final --save battle_938.blend --text-pass --render --frames 1-900
#    (hoặc: blender -b -P battle_938.py -- --quality final ...)
#    Có thể chạy nhiều tiến trình song song với các khoảng --frames khác nhau; frame đã có sẽ bỏ qua.
# 3) Nhạc + SFX + mix với giọng
python3 audio.py
# 4) Ghép video
python3 make_video.py            # → battle_938.mp4
```

Thử nhanh: `python3 battle_938.py --lite --quality draft --no-save --stills 75,240,430,570,680,850 --out /tmp/st`

`battle_938.py` tự chạy **QA** và ghi `render/qa_report.json`: khoảng cách camera tới địa hình/mặt
nước/cọc/thuyền ở mọi frame (không xuyên vật thể), thuyền chồng lấn (0), chữ trong vùng an toàn 9:16,
và **bố cục**: ở shot bám theo (`S4b_LowTracking`, `S4d_LowHero`) thuyền chính phải luôn nằm trong khung
dọc. Lớp chữ tự kiểm tra alpha của frame có chữ đầu tiên và dừng nếu ảnh trống.

## Thiết lập render & giới hạn phần cứng

Máy dựng là **CPU 4 nhân, không GPU**. Để 900 frame render được trong vài giờ:

- Cảnh 3D render ở **540×960, 10 samples + OpenImageDenoise**, motion blur bật, rồi **upscale lanczos
  + làm nét nhẹ lên 1080×1920** khi ghép; **lớp chữ render trực tiếp 1080×1920** nên luôn sắc nét.
- Tối ưu đã áp dụng: shader nước/địa hình dùng noise 3D trôi theo thời gian thay vì 4D, giảm số tầng
  noise; volume ray-marching có bias; tắt volume ở shot không nhìn thấy (haze dưới nước/top-down…).
- Trên máy mạnh/GPU: `--quality hq` render thẳng 1080×1920, 32 samples (hoặc `fine` = 720×1280).

Màu: AgX – Medium High Contrast, grading Lift/Gamma/Gain (bóng tối hơi lạnh, vùng sáng ấm),
bloom nhẹ, vignette, méo ống kính rất nhẹ — tông phim tài liệu hơi trầm, không UI game.
