# Video 2D: Tìm hướng bằng các vì sao

Video dọc **9:16 (1080×1920), 30 giây, 30 fps**, có **lời đọc giọng nam miền Bắc** và nhạc nền. Hình và nhạc đều được tạo bằng code. Lời đọc được tạo bằng mô hình chuyển văn bản thành giọng nói mã nguồn mở.

**File video:** [`output/tim-huong-bang-sao_9x16.mp4`](output/tim-huong-bang-sao_9x16.mp4) (H.264 + AAC, mở được trên iPhone và MacBook, đăng được lên TikTok, Reels, Shorts)

## Nội dung và lời đọc

| Thời gian | Cảnh | Lời đọc |
|---|---|---|
| 0–3,2 s | Tiêu đề, có sao băng | "Không có la bàn? Hãy tìm hướng bằng các ngôi sao!" |
| 3,2–7,1 s | **Bước 1:** chòm Bắc Đẩu, 7 sao hình cái gáo | "Bước một: tìm chòm Bắc Đẩu, bảy ngôi sao sáng xếp thành hình cái gáo." |
| 7,1–11,4 s | **Bước 2:** nối 2 sao mép gáo, kéo dài 5 lần (đếm 1→5) | "Bước hai: nối hai sao ở mép ngoài gáo, rồi kéo dài thêm khoảng năm lần." |
| 11,4–17,3 s | **Bước 3:** Sao Bắc Cực đứng yên, các sao khác quay quanh. Gióng xuống chân trời là hướng **BẮC** | "Bước ba: đó là Sao Bắc Cực, gần như đứng yên, luôn chỉ hướng Bắc. Ở Việt Nam, nó chỉ cao một, hai nắm tay." |
| 17,3–21,8 s | **Bước 4:** hướng mặt về Sao Bắc Cực, dang tay | "Bước bốn: hướng mặt về Sao Bắc Cực. Tay phải là Đông, tay trái là Tây, sau lưng là Nam." |
| 21,8–27,2 s | **Nam bán cầu:** Nam Thập Tự, kéo dài trục dọc 4,5 lần tới cực Nam, gióng xuống là hướng **NAM** | "Ở Nam bán cầu, tìm chòm Nam Thập Tự. Kéo dài trục dọc bốn lần rưỡi, gióng xuống là hướng Nam." |
| 27,2–30 s | Thẻ ghi nhớ tóm tắt | "Lưu lại để dùng khi cần nhé!" |

Hình ảnh bám theo lời đọc: mỗi chi tiết xuất hiện đúng lúc giọng đọc nhắc tới, ví dụ hai sao mép gáo sáng lên khi nghe "nối hai sao", các vạch đếm chạy khi nghe "kéo dài", và mũi tên ĐÔNG, TÂY, NAM hiện theo từng chữ.

Vị trí các sao lấy từ toạ độ thật (J2000), chiếu quanh thiên cực. Vì vậy tỉ lệ "khoảng 5 lần" và "khoảng 4,5 lần" trong video đúng như trên bầu trời thật.

## Giọng đọc

- Mô hình [VieNeu-TTS v3 Turbo](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo) của Phạm Nguyễn Ngọc Bảo ([GitHub](https://github.com/pnnbao97/VieNeu-TTS)), giấy phép **Apache-2.0**, chạy trên CPU. Dùng giọng có sẵn **Anh Khôi** (nam, miền Bắc, phong cách kể chuyện).
- Theo tác giả, các giọng có sẵn được người đọc đồng ý cho dùng để tạo giọng nhân tạo, và âm thanh tạo ra được dùng cho cả nội dung thương mại.
- Mỗi câu được đọc 8 lần. Bản được chọn là bản mà Whisper (large-v3-turbo) nhận dạng đúng nhất. Sau đó cắt khoảng lặng, tăng nhịp 1,1 lần và chuẩn hoá âm lượng. Kết quả nằm ở `voice/`.
- Khi đang có lời đọc, nhạc nền tự giảm khoảng 7 dB và hiệu ứng giảm khoảng 3 dB, để nghe rõ lời. Âm lượng chung khoảng −14 LUFS, mức thường dùng cho TikTok và Reels.

## Xem thử và xuất lại video

Chạy các lệnh sau trong thư mục `video-tim-huong-bang-sao/`:

```bash
# Xem thử hình trong trình duyệt (bấm vào khung hình để phát lại, phím Space để tạm dừng)
python3 -m http.server 8000      # rồi mở http://localhost:8000

# Xuất lại MP4 (cần Node.js, Python 3 + numpy, ffmpeg; trên Mac: brew install node ffmpeg && pip3 install numpy)
npm i playwright && npx playwright install chromium   # chỉ cần làm một lần
node tools/render.cjs                    # → output/tim-huong-bang-sao_9x16.mp4 (khoảng 2 phút)
node tools/render.cjs --snap 5,12.5,20   # chỉ chụp vài khung hình PNG vào build/snap/
```

Xuất lại video không cần tạo lại giọng đọc, vì `voice/` đã có sẵn. Nếu muốn sửa lời đọc thì sửa `LINES` trong `tools/make_voice.py` rồi chạy:

```bash
python3 -m venv .venv-tts && .venv-tts/bin/pip install vieneu==3.7.1 faster-whisper
.venv-tts/bin/python tools/make_voice.py synth --takes 8   # đọc mỗi câu 8 lần và chấm điểm
.venv-tts/bin/python tools/make_voice.py build --tempo 1.1 # xử lý bản tốt nhất → voice/
node tools/render.cjs
```

Lần chạy đầu sẽ tải mô hình từ Hugging Face (khoảng 2 GB).

## Cấu trúc

- `index.html` và `scene.js`: toàn bộ hoạt hình (Canvas 2D). Hàm `renderFrame(t)` vẽ khung hình tại giây `t`. Chữ trên màn hình nằm trong `CAPTIONS`. Nhịp `T` và máy quay `CAM` được tính từ độ dài từng câu đọc và mốc thời gian của các từ khoá.
- `voice/`: 8 file lời đọc (`vo_*.wav`) và `voice.js` chứa độ dài từng câu, mốc thời gian từ khoá.
- `tools/make_voice.py`: tạo, chấm điểm và xử lý lời đọc (VieNeu-TTS + Whisper).
- `tools/render.cjs`: mở trang trong Chromium, chụp 900 khung hình (chạy song song), gọi script âm thanh rồi ghép bằng ffmpeg.
- `tools/make_audio.py`: tổng hợp nhạc nền (pad Rê trưởng, arpeggio, trống nhẹ) và hiệu ứng (chuông, tiếng gõ, tiếng "vút") khớp với `scene.js`, rồi trộn với lời đọc và tự giảm nhạc khi có lời.
- `fonts/`: font Be Vietnam Pro (giấy phép SIL OFL 1.1, xem `fonts/OFL-LICENSE.txt`).
