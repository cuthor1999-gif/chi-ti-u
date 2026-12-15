# TRẬN CHI LĂNG 1427 — Video bản đồ quân sự 2D/2.5D

| Thông số | Giá trị |
|---|---|
| File video | `TRAN_CHI_LANG_1427.mp4` |
| Thời lượng | 60 giây = 1800 khung hình @ 30 fps |
| Khung hình | 1920×1080 (16:9) |
| Mã hoá | MP4 · H.264 High, ~9,8 Mb/s (video) + AAC 256 kb/s, 48 kHz stereo (âm thanh) · ~75 MB |
| Kiểm tra (ffprobe) | video 60,000 s / 1800 khung · âm thanh 60,000 s · container 60,000 s · độ to −14,1 LUFS |
| Dựng & render | Blender 5.3 (Python `bpy`) — EEVEE cho cảnh 3D, Video Sequencer cho chữ/âm thanh |
| Lời dẫn | Giọng **VI Adam** (SaydiVoice, `vi-adam`), tiếng Việt |

## Kịch bản

| Thời gian | Nội dung hình | Lời dẫn |
|---|---|---|
| 0–5 s | Bản đồ Đại Việt cổ, máy quay lao xuống ải Chi Lăng, núi "mọc" lên (2.5D), đội hình quân Minh ngoài cửa ải, cờ Lam Sơn bật lên trên các điểm cao, chữ lớn **LAM SƠN BÁ ĐẠO ĐẾN MỨC NÀO?** + trống trận | Ngày xưa, quân Lam Sơn bá đạo như thế nào? *(trống trận)* Cứ hỏi mười vạn quân Minh thì biết! |
| 5–15 s | Toàn cảnh: Đông Quan bị vây, viện binh Liễu Thăng (10 vạn) từ ải Nam Quan tiến xuống | Năm 1427, mười vạn viện binh nhà Minh do Liễu Thăng cầm đầu, ồ ạt tràn qua ải Nam Quan. Chúng quyết giải vây cho Vương Thông, đang bị nghĩa quân Lam Sơn vây chặt trong thành Đông Quan. |
| 15–27 s | Bay vào thung lũng Chi Lăng: núi đá hiểm trở, sương mù, lối đi hẹp, núi Mã Yên | Nhưng muốn tới Đông Quan, chúng phải vượt ải Chi Lăng. Một thung lũng hẹp dài chừng bốn cây số, phía tây là núi đá hiểm trở, phía đông là núi đất rừng rậm, giữa lòng là sông Thương. Đoàn quân đông đảo bị kéo thành một vệt dài, không thể xoay trở. |
| 27–40 s | Thế trận: phục binh hai bên sườn núi, toán nghi binh nhử địch vào sâu | Lê Lợi đã giăng sẵn thiên la địa võng. Các tướng Lê Sát, Lưu Nhân Chú đem quân tinh nhuệ phục kín hai bên sườn núi. Tướng Trần Lựu giả thua, vừa đánh vừa lui, nhử giặc vào sâu trong ải. Liễu Thăng kiêu ngạo, dẫn hơn trăm kỵ binh lao lên trước, sa thẳng vào bẫy! |
| 40–50 s | Mưa tên, phục binh đổ xuống gọng kìm, tiên phong quân Minh tan vỡ, cờ soái đổ ở núi Mã Yên | Hiệu lệnh vang lên! Phục binh hai bên ào ạt đổ xuống, tên bắn như mưa. Liễu Thăng bị chém tại núi Mã Yên! Mất chủ tướng, quân tiên phong hoảng loạn, giẫm đạp lên nhau, tan tác giữa lối hẹp. |
| 50–60 s | Kéo ra toàn cảnh: mũi tiến công tới Xương Giang, quân Minh rút về Đông Quan, thẻ kết | Thừa thắng, nghĩa quân truy kích, diệt gọn tàn quân ở Xương Giang. Vương Thông ở Đông Quan buộc phải xin hòa, rút quân về nước. Hai mươi năm đô hộ của giặc Minh, chấm dứt từ đây! |

Lời dẫn đọc liền mạch từ 0,25 s đến 59 s (17 câu, nghỉ giữa hai câu ≤ 0,55 s). Toàn bộ kịch bản nằm trong `scripts/narration.py`;
`vo_fit.py` xếp từng câu vào đúng khung thời gian của cảnh hình và tính thời điểm phụ đề từ khoảng ngắt thật trong giọng đọc.

**Ghi chú lịch sử:** kịch bản gốc ghi "Tướng Liễu Thăng bị bắt". Theo sử liệu (Đại Việt sử ký toàn thư, Lam Sơn thực lục), Liễu Thăng bị phục binh chém tại núi Mã Yên (tháng 10/1427), nên lời dẫn, phụ đề và nhãn trên bản đồ dùng "**bị chém / tử trận**". Muốn đổi lại: sửa câu `05b` trong `scripts/narration.py` và nhãn `lieu_thang` trong `scripts/chilang_runtime.py`, rồi chạy lại các bước tương ứng. Các chi tiết khác (10 vạn viện binh, Trần Lựu giả thua nhử địch, Lê Sát – Lưu Nhân Chú phục binh, Liễu Thăng dẫn hơn trăm kỵ binh đi trước, Vương Thông xin hòa) theo sách giáo khoa và tài liệu tuyên truyền của huyện Chi Lăng.

Quy ước màu (theo sách giáo khoa lịch sử): **đỏ** = nghĩa quân Lam Sơn, **xanh sẫm** = quân Minh.

## Cấu trúc thư mục

```
output/
├── TRAN_CHI_LANG_1427.mp4        video hoàn chỉnh
└── project/
    ├── chilang_1427.blend         file Blender: cảnh WORLD (bản đồ 3D, quân, cờ, camera) + cảnh EDIT (VSE: chữ, phụ đề, lớp phủ, âm thanh, xuất MP4)
    ├── scripts/
    │   ├── fetch_data.py          tải độ cao địa hình (AWS Terrain Tiles), sông/biên giới/bờ biển (Natural Earth), font
    │   ├── geo.py                 phép chiếu (1 đơn vị Blender = 1 km, gốc tại ải Chi Lăng), địa danh
    │   ├── build_map.py           lưới địa hình, dòng chảy sông, vẽ bản đồ giấy cổ 8K, tuyến hành quân quân Minh
    │   ├── gen_sprites.py         atlas cờ, khói bụi, lớp phủ (vignette, ánh sáng, dải nền chữ)
    │   ├── narration.py           kịch bản thuyết minh: 6 đoạn, 17 câu, khung thời gian, phụ đề
    │   ├── voiceover.py           tạo lời dẫn giọng VI Adam (SaydiVoice API; khoá đọc từ biến môi trường SAYDI_API_KEY)
    │   ├── vo_fit.py              xếp câu vào khung thời gian, đề xuất tốc độ đọc, tính phụ đề → vo_timing.json
    │   ├── audio.py               nhạc sử thi (MIDI → FluidSynth), hiệu ứng (trống, gió, tên bay, gươm giáo, hò reo), trộn & chuẩn hoá −14 LUFS
    │   ├── chilang_runtime.py     toàn bộ chuyển động là hàm của số khung hình (được nhúng vào .blend)
    │   ├── build_scene.py         dựng cảnh WORLD trong .blend
    │   ├── render.py              render khung hình WORLD → render/world/####.png (chạy được nhiều tiến trình song song)
    │   ├── build_edit.py          dựng cảnh EDIT (VSE)
    │   └── render_final.py        render cảnh EDIT → MP4
    └── assets/
        ├── data/      DEM, tuyến đường, dữ liệu Natural Earth
        ├── textures/  bản đồ 8K (vùng + chi tiết Chi Lăng), cờ, lớp phủ
        ├── fonts/     Be Vietnam Pro, Playfair Display (giấy phép OFL)
        ├── voice/     clips/ (17 câu lời dẫn, WAV 24 kHz), speeds.json, vo_timing.json
        └── audio/     score.mid, music.wav, sfx.wav, mix_final.wav (bản trộn cuối, 60,000 s)
```

Thư mục `render/world/` (1800 PNG, vài GB) không được đưa lên git; tạo lại bằng `render.py`.

## Mở / chỉnh trong Blender

* Cần **Blender 5.3** trở lên. Khi mở file, bật *Allow Execution / Auto Run Python Scripts* để chuyển động (quân, cờ, nhãn, sương…) chạy theo khung hình — camera đã được đặt keyframe sẵn.
* Cảnh **WORLD**: xem và render khung hình 3D. Cảnh **EDIT**: ghép khung hình + chữ + âm thanh, `Render Animation` ra MP4.

## Dựng lại từ đầu (Python 3.13 + `pip install bpy==5.3.* numpy scipy scikit-image pillow requests mido fonttools`, cùng `fluidsynth`, `fluid-soundfont-gm`, `ffmpeg`)

```bash
cd output/project/scripts
python fetch_data.py && python build_map.py && python gen_sprites.py
SAYDI_API_KEY=... python voiceover.py
python vo_fit.py            # thêm --speeds rồi chạy lại voiceover.py nếu đoạn nào thừa/thiếu thời gian
python audio.py
python build_scene.py
python render.py 1 1800 & python render.py 1 1800 & wait     # ~1,5–2 giờ trên 4 nhân CPU
python build_edit.py && python render_final.py                  # ~4 phút; tự cắt đúng 60,000 s bằng ffmpeg
```

## Nguồn dữ liệu & giấy phép

* Độ cao địa hình: AWS Open Data *Terrain Tiles* (Mapzen/Tilezen; tổng hợp từ SRTM, ETOPO1 và các nguồn khác).
* Sông, biên giới, bờ biển: Natural Earth (public domain).
* Font: Be Vietnam Pro, Playfair Display — SIL Open Font License (kèm file giấy phép trong `assets/fonts`).
* Soundfont FluidR3_GM (MIT) để render nhạc MIDI tự soạn; hiệu ứng âm thanh tổng hợp bằng numpy/scipy.
* Lời dẫn: SaydiVoice, giọng `vi-adam`.
