# Video 2D: Tìm hướng bằng các vì sao

Video dọc **9:16 (1080×1920), 30 giây, 30 fps**, có nhạc nền. Toàn bộ hình và tiếng đều được tạo bằng code.

**File video:** [`output/tim-huong-bang-sao_9x16.mp4`](output/tim-huong-bang-sao_9x16.mp4) (H.264 + AAC, mở được trên iPhone và MacBook, đăng được lên TikTok, Reels, Shorts)

## Nội dung

| Thời gian | Cảnh |
|---|---|
| 0–3 s | Tiêu đề "Tìm hướng bằng các vì sao", có sao băng |
| 3–8 s | **Bước 1:** tìm chòm Bắc Đẩu, 7 sao hình cái gáo (vẽ dần từng sao) |
| 8–12,6 s | **Bước 2:** nối 2 sao ở mép ngoài gáo, kéo dài thêm khoảng 5 lần (đếm 1→5) |
| 12,8–18 s | **Bước 3:** Sao Bắc Cực đứng yên, các sao khác quay quanh nó. Gióng xuống chân trời là hướng **BẮC**. Ở Việt Nam, sao chỉ cao 1–2 nắm tay so với chân trời |
| 18–22 s | **Bước 4:** hướng mặt về Sao Bắc Cực rồi dang tay: phải là ĐÔNG, trái là TÂY, sau lưng là NAM |
| 22–27 s | **Nam bán cầu:** chòm Nam Thập Tự, kéo dài trục dọc khoảng 4,5 lần để tìm cực Nam, gióng xuống là hướng **NAM** |
| 27–30 s | Thẻ ghi nhớ tóm tắt |

Vị trí các sao lấy từ toạ độ thật (J2000), chiếu quanh thiên cực. Vì vậy tỉ lệ "khoảng 5 lần" và "khoảng 4,5 lần" trong video đúng như trên bầu trời thật.

## Xem thử và xuất lại video

Chạy các lệnh sau trong thư mục `video-tim-huong-bang-sao/`:

```bash
# Xem thử trong trình duyệt (bấm vào khung hình để phát lại, phím Space để tạm dừng)
python3 -m http.server 8000      # rồi mở http://localhost:8000

# Xuất lại MP4 (cần Node.js, Python 3 + numpy, ffmpeg; trên Mac: brew install node ffmpeg && pip3 install numpy)
npm i playwright && npx playwright install chromium   # chỉ cần làm một lần
node tools/render.cjs                    # → output/tim-huong-bang-sao_9x16.mp4 (khoảng 2 phút)
node tools/render.cjs --snap 5,12.5,20   # chỉ chụp vài khung hình PNG vào build/snap/
```

## Cấu trúc

- `index.html` và `scene.js`: toàn bộ hoạt hình (Canvas 2D). Hàm `renderFrame(t)` vẽ khung hình tại giây `t`. Muốn sửa lời thoại thì xem `CAPTIONS`, sửa nhịp thì xem `T` và `CAM`.
- `tools/render.cjs`: mở trang trong Chromium, chụp 900 khung hình (chạy song song), gọi script âm thanh rồi ghép bằng ffmpeg.
- `tools/make_audio.py`: tổng hợp nhạc nền (pad Rê trưởng, arpeggio, trống nhẹ) và hiệu ứng (chuông, tiếng gõ, tiếng "vút"), khớp đúng các mốc trong `scene.js`. Âm lượng chuẩn khoảng −15 LUFS.
- `fonts/`: font Be Vietnam Pro (giấy phép SIL OFL 1.1, xem `fonts/OFL-LICENSE.txt`).
