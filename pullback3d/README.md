# Pullback 3D: Dãy Hoàng Liên Sơn → toàn cảnh miền Bắc

Video dọc 9:16, 10 giây: camera bắt đầu sát đỉnh **Fansipan (3.143 m)**, lùi dần và bay cao
lên ~830 km để thấy **toàn bộ miền Bắc Việt Nam**. Toàn bộ địa hình và ảnh vệ tinh là **dữ liệu thật**:

| Lớp | Nguồn | Độ phân giải |
|---|---|---|
| Ảnh vệ tinh | ESA WorldCover — ảnh tổng hợp trung vị Sentinel-2 L2A năm 2020 + 2021 (CC-BY 4.0) | 10 m |
| Địa hình | Copernicus DEM GLO-30 / GLO-90 | 30 m / 90 m |
| Biên giới | Natural Earth 10m | 1:10 triệu |
| Font | Be Vietnam Pro (SIL OFL) | — |

## Cách chạy

```bash
pip install -r requirements.txt          # + ffmpeg, Mesa EGL (render bằng CPU, không cần GPU)
python fetch_data.py                     # tải dữ liệu thật (~1,5 GB) vào data/
python build_assets.py textures          # ghép 2 năm ảnh, khử mây/khói mù, chỉnh màu
python build_assets.py mesh demo         # lưới địa hình nhẹ
python build_assets.py mesh full         # lưới địa hình chi tiết (~1,8 triệu đỉnh)
python render.py --preset demo           # bản nhẹ 540x960 @30fps  → out/..._demo.mp4
python render.py --preset full           # bản full 1080x1920 @60fps → out/..._full.mp4
python render.py --preset demo --stills 0,5,10   # xuất ảnh tĩnh để kiểm tra
```

## Cấu trúc

- `config.py` — đường bay camera (điểm đầu/cuối, góc nhìn, phóng đại địa hình), các tầng dữ liệu
- `fetch_data.py` — tải ảnh Sentinel-2, DEM, biên giới, font (cắt theo hệ toạ độ AEQD tâm Fansipan)
- `build_assets.py` — xử lý ảnh (ghép năm, khử mây, chỉnh màu, biển), mặt nạ "spotlight" Việt Nam,
  lưới tam giác thích ứng (dày ở Fansipan, thưa dần ra xa)
- `shaders.py` — GLSL: 5 tầng texture lồng nhau, đổ bóng địa hình, khí quyển (tán xạ Rayleigh + Mie),
  Trái Đất cong
- `camera.py`, `render.py` — dựng khung hình bằng OpenGL headless (EGL/llvmpipe) → ffmpeg H.264
- `overlay.py` — nhãn tiếng Việt bám theo bản đồ, viền biên giới phát sáng, tiêu đề, ghi nguồn

## Tinh chỉnh nhanh

- Đổi điểm bắt đầu / kết thúc: `START`, `END` trong `config.py`
  (`dist` = khoảng cách camera, `heading` = hướng nhìn, `pitch` = góc cúi, `exag` = phóng đại độ cao)
- Đổi nhãn / thời điểm xuất hiện: `LABELS`, `TITLE_T` trong `overlay.py`
- Đổi màu ảnh: `GRADE` trong `build_assets.py`; khí quyển/ánh nắng: `LOOK` trong `render.py`
