# Video 2D: tìm 1 lọ độc trong 256 lọ bằng 8 que thử

Video hoạt hình (1920×1080, 30 khung/giây, có giọng đọc tiếng Việt, phụ đề và hiệu ứng âm thanh, dài 3 phút 17 giây) giải thích câu đố:
có 256 lọ nước lọc, đúng 1 lọ có độc, và 8 que thử. Que gặp nước có độc chuyển **đỏ**, không có độc thì **xanh**.

## Lời giải trong 4 bước

1. Đánh số các lọ từ 0 đến 255. Ghi lên 8 que các giá trị 128, 64, 32, 16, 8, 4, 2, 1.
2. Viết số của mỗi lọ thành tổng các giá trị đó (chính là hệ nhị phân 8 chữ số), rồi nhỏ một giọt của lọ lên đúng các que có trong tổng. Ví dụ lọ 13 = 8 + 4 + 1 → nhỏ lên que 8, 4 và 1.
3. Thử cả 8 que cùng lúc, chỉ một lượt.
4. Cộng giá trị các que đỏ là ra số của lọ độc. Ví dụ que 128, 32, 16, 2 đỏ → 128 + 32 + 16 + 2 = 178. Cả 8 que xanh → lọ số 0.

Vì sao đủ: mỗi que cho 2 kết quả, 8 que cho 2⁸ = 256 kiểu màu, đúng bằng số lọ, và không có hai lọ nào trùng mã.

## Các file

| File | Nội dung |
| --- | --- |
| `thu-doc-256-lo.mp4` | Video đã xuất sẵn, mở được trên iPhone và Mac |
| `index.html` | Trình phát tương tác: phát/tạm dừng, tua, chương, tốc độ, tự chọn lọ độc (lời đọc cũng đọc đúng số lọ đã chọn) |
| `js/core.js` | Bảng màu, hàm vẽ lọ nước, que thử, giọt nước, đầu lâu, phụ đề nhiều màu |
| `js/scenes1.js` | Cảnh 1–4: mở đầu, bài toán, ví dụ 8 lọ 3 que, cây nhị phân “vì sao 8 que là đủ” |
| `js/scenes2.js` | Cảnh 5–8: 256 lọ và 8 que, thử và đọc kết quả, vì sao luôn đúng, tóm tắt |
| `js/engine.js` | Dòng thời gian (tự kéo giãn từng đoạn cho vừa lời đọc), hàm `render(T)` vẽ khung hình tại giây T, hiệu ứng âm thanh bằng Web Audio, phát lời đọc |
| `js/player.js` | Giao diện trình phát và móc nối để xuất MP4 |
| `js/voice-data.js` | Vị trí và độ dài từng đoạn lời đọc (tạo tự động) |
| `voice/script.json` | Lời đọc của từng câu phụ đề, số viết thành chữ |
| `voice/narration.mp3`, `voice/numbers.mp3` | Giọng đọc đã tạo sẵn; `numbers.mp3` chứa mã nhị phân, các số và cụm từ để ghép câu theo lọ độc được chọn |
| `voice/make_voice.py` | Script tạo lại giọng đọc bằng Piper |
| `render.mjs` | Script xuất MP4 bằng Chromium (Playwright) + ffmpeg |
| `fonts/` | Font Be Vietnam Pro (giấy phép SIL OFL, xem `fonts/OFL.txt`) |

Mỗi khung hình là một hàm thuần của thời gian `T`, nên trình phát và bản MP4 cho ra hình giống hệt nhau.

## Xem trình phát tương tác trên Mac

```bash
cd video-thu-thuoc-doc
python3 -m http.server 8000
# mở http://localhost:8000 bằng Safari hoặc Chrome
```

Phím tắt: Space phát/tạm dừng, ← → tua 5 giây, F toàn màn hình, M tắt tiếng.
Lời đọc cần mở qua `http://` như trên (mở thẳng file `index.html` thì chỉ có hiệu ứng âm thanh).
Thêm `?p=42` vào địa chỉ để chọn lọ độc số 42.

## Xuất lại MP4 trên Mac

```bash
brew install node ffmpeg
cd video-thu-thuoc-doc
npm install playwright
npx playwright install chromium
node render.mjs                          # → thu-doc-256-lo.mp4 (lọ độc số 178)
node render.mjs --p 42 --out lo-42.mp4   # chọn lọ độc khác
node render.mjs --preview 10,60,140      # chỉ lưu vài khung hình PNG vào preview/
```

## Giọng đọc

Giọng đọc được tạo bằng [Piper](https://github.com/OHF-Voice/piper1-gpl), giọng `vi_VN-vais1000-medium`
(một giọng nữ miền Bắc, huấn luyện từ bộ dữ liệu VAIS-1000, giấy phép CC BY 4.0). Lời đọc nằm trong
`voice/script.json`, mỗi dòng ứng với một câu phụ đề. Muốn sửa lời rồi tạo lại:

```bash
pip3 install piper-tts numpy
# tải vi_VN-vais1000-medium.onnx và vi_VN-vais1000-medium.onnx.json từ
# https://huggingface.co/rhasspy/piper-voices/tree/main/vi/vi_VN/vais1000/medium
python3 voice/make_voice.py --model ~/Downloads/vi_VN-vais1000-medium.onnx
node render.mjs
```

Khi một câu đọc dài hơn khoảng thời gian dành cho nó, phần hình của đoạn đó tự chậm lại cho vừa,
nên không cần chỉnh tay thời điểm các cảnh.
