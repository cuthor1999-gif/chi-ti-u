# Bên trong chip M1 — video dọc 9:16, 20 giây

Video hoạt hình phóng to liên tục từ **con chip Apple M1** xuống tận **một bóng bán dẫn FinFET**.
Toàn bộ hình ảnh được vẽ bằng code (HTML Canvas), không dùng ảnh hay video có sẵn.

- Kích thước: 1080 × 1920 (9:16), 20 giây, 30 khung hình/giây
- Định dạng xuất: MP4 H.264 — xem được ngay trên iPhone, Mac, TikTok, Reels, Shorts
- Video đã xuất sẵn: [`out/m1-chip-zoom.mp4`](out/m1-chip-zoom.mp4)

## Kịch bản

| Thời gian | Cảnh |
|---|---|
| 0 – 3 s | Chip M1 dạng 3D xoay nhẹ, tiêu đề mở đầu |
| 3 – 4,3 s | Nhìn thẳng gói chip: SoC M1 và 2 khối RAM nằm chung một đế |
| 4,5 – 7,8 s | Quét "tia X" vào đế silicon: GPU, CPU, Neural Engine, cache… |
| 8,3 – 10,8 s | Nhân Firestorm: cache, giải mã lệnh, ALU, FPU… |
| 11,4 – 13,4 s | Mạch logic của ALU: các tế bào cổng logic và dây đồng |
| 14 – 15,9 s | Một cổng NAND gồm 4 bóng bán dẫn |
| 16,6 – 20 s | Bóng bán dẫn FinFET 3D bật/tắt, electron chạy qua vây silicon; kết: "16 tỷ" |

Góc dưới có thước tỉ lệ và độ phóng đại (từ ×1 đến hàng trăm nghìn lần).

## Xem nhanh trên Mac / iPhone

Mở `index.html` bằng Safari hoặc Chrome (nhấp đúp là được, không cần cài gì).

- Chạm / bấm chuột hoặc phím cách: dừng / chạy
- `←` `→`: tua 1 giây · `R`: xem lại từ đầu
- Thêm `?t=12.5` vào cuối địa chỉ để xem đứng một khung hình

## Xuất lại video MP4 (trên Mac)

Cần [Node.js](https://nodejs.org) 18 trở lên và ffmpeg:

```bash
brew install node ffmpeg        # nếu chưa có
cd m1-video
npm install                     # cài Playwright
npx playwright install chromium # tải trình duyệt dùng để vẽ
npm run render                  # → out/m1-chip-zoom.mp4 (khoảng 3–5 phút)
```

Tuỳ chọn:

```bash
node render.cjs --fps 60 --blur 2          # 60 fps, mượt hơn
node render.cjs --blur 1                   # tắt nhoè chuyển động, xuất nhanh hơn
node render.cjs --crf 14                   # chất lượng cao hơn (file nặng hơn)
node render.cjs --from 16 --to 20          # chỉ xuất một đoạn
node render.cjs --stills 1,6,9.5,15,19     # chỉ xuất vài khung hình PNG vào out/stills
node render.cjs --out ten-khac.mp4
```

## Các file

| File | Nội dung |
|---|---|
| `m1.js` | Toàn bộ hoạt hình: 6 cấp độ phóng, camera, nhãn chữ, hàm `renderFrame(t)` |
| `index.html` | Trang xem trực tiếp trong trình duyệt |
| `render.cjs` | Vẽ từng khung bằng Chromium không giao diện rồi ghép bằng ffmpeg |
| `fonts.css` | Phông Be Vietnam Pro và JetBrains Mono nhúng sẵn (giấy phép SIL OFL 1.1) |

Muốn sửa chữ, màu hay thời lượng từng cảnh: xem mảng `TITLES` (tiêu đề), `ZC` (tốc độ phóng theo thời gian)
và các hàm `drawL0` … `drawL5` (từng cấp độ) trong `m1.js`.

## Ghi chú

- Bố trí các khối trên đế silicon, trong nhân CPU và các tế bào logic là **hình minh hoạ cách điệu**,
  không phải ảnh chụp thật; kích thước ở cấp bóng bán dẫn cũng chỉ gần đúng. "5 nm" là tên tiến trình
  sản xuất, không phải kích thước đo được của bóng bán dẫn.
- Số liệu dùng theo thông tin công khai: khoảng 16 tỷ bóng bán dẫn, die ~120 mm², tiến trình 5 nm,
  nhân Firestorm 3,2 GHz giải mã 8 lệnh mỗi chu kỳ, RAM hợp nhất 8–16 GB LPDDR4X.
- Video không dùng logo Apple. Apple và M1 là thương hiệu của Apple Inc.; video này không liên kết với Apple.
