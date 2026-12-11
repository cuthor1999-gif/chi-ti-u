# Lời thoại: Raptor 3 (25 giây)

Lời đọc bám theo chữ trên video, mỗi câu canh đúng lúc chữ đó hiện ra.
Tốc độ khoảng 4–5 tiếng mỗi giây: đọc nhanh, giọng hào hứng, nhấn vào các con số.

## Kịch bản

| # | Thời gian | Chữ trên màn hình | Lời thoại |
|---|---|---|---|
| 1 | 0:00,15 – 0:01,45 | CHỈ NẶNG 1,5 TẤN | Chỉ nặng 1,5 tấn… |
| 2 | 0:01,50 – 0:03,20 | NHƯNG ĐẨY ĐƯỢC 280 TẤN | nhưng đẩy được 280 tấn! |
| 3 | 0:03,30 – 0:05,85 | Bí mật nằm bên trong · RAPTOR 3 · ĐỘNG CƠ ĐỐT TẦNG TOÀN DÒNG | Bí mật nằm bên trong: động cơ đốt tầng toàn dòng. |
| 4 | 0:06,30 – 0:09,80 | 01 BƠM TURBO · Hút nhiên liệu siêu lạnh · OXY LỎNG · MÊTAN LỎNG | Bơm turbo hút nhiên liệu siêu lạnh: oxy lỏng và mêtan lỏng. |
| 5 | 0:10,15 – 0:12,20 | 02 2 BUỒNG ĐỐT SƠ BỘ · Khí cháy quay tuabin – tuabin kéo bơm | Hai buồng đốt sơ bộ quay tuabin, kéo bơm. |
| 6 | 0:12,30 – 0:14,10 | FULL-FLOW · 100% nhiên liệu đi qua tuabin | Toàn bộ nhiên liệu đều đi qua tuabin. |
| 7 | 0:14,25 – 0:15,95 | 03 BUỒNG ĐỐT CHÍNH · Khí nóng gặp khí nóng | Buồng đốt chính: khí nóng gặp khí nóng. |
| 8 | 0:16,15 – 0:18,60 | > 3.000°C · > 300 bar, như ở đáy biển sâu 3 km | Hơn 3.000 độ, áp suất như biển sâu 3 cây số! |
| 9 | 0:18,70 – 0:21,45 | 04 3 THẾ HỆ RAPTOR · Mạnh hơn · Nhẹ hơn · Gọn hơn | Ba thế hệ Raptor: mạnh hơn, nhẹ hơn, gọn hơn. |
| 10 | 0:21,50 – 0:23,45 | 33 × RAPTOR 3 · TỔNG LỰC ĐẨY ~9.240 TẤN | 33 động cơ: đẩy hơn 9.000 tấn! |
| 11 | 0:23,50 – 0:24,60 | THEO DÕI ĐỂ XEM THÊM | Theo dõi để xem thêm! |

## Các file

- `loi-thoai.srt`: 11 câu thoại kèm mốc thời gian. Dùng để tạo giọng đọc, hoặc làm phụ đề nếu muốn.
- `../out/raptor3_9x16_25s_cho-long-tieng.mp4`: video để thêm giọng đọc vào. Nhạc nền và tiếng động cơ
  đã được hạ khoảng 9–10 dB ở những đoạn có lời, còn các tiếng nổ chỉ hạ nhẹ để vẫn mạnh.
  Thêm giọng vào bản này là nghe rõ ngay, không phải chỉnh âm lượng.
- `../out/raptor3_9x16_25s.mp4`: bản gốc, không có lời.

## Thêm giọng đọc bằng CapCut

**Trên MacBook (CapCut bản máy tính):**

1. Tạo dự án mới, kéo `raptor3_9x16_25s_cho-long-tieng.mp4` vào timeline.
2. Vào mục Văn bản, chọn nhập phụ đề từ máy, rồi chọn `loi-thoai.srt`. 11 câu sẽ nằm đúng mốc thời gian.
3. Chọn tất cả các câu, mở thẻ Chuyển văn bản thành giọng nói, chọn một giọng tiếng Việt.
4. Giọng đọc được đặt thành một track âm thanh riêng. Nếu không muốn hiện chữ, xoá track phụ đề đi rồi xuất video.

**Trên iPhone:** thêm từng câu làm văn bản ở đúng thời điểm trong bảng, chọn Chuyển văn bản thành giọng nói,
rồi xoá phần chữ. Muốn tự đọc thì dùng mục Ghi âm và đọc theo bảng.

**Mẹo:**

- Câu nào giọng đọc dài hơn khung giờ thì tăng tốc riêng đoạn giọng đó lên 1,1–1,2×.
- Nếu giọng máy đọc sai, sửa chữ trong phụ đề theo cách đọc: "Raptor" thành "Ráp-tơ", "turbo" thành "tuốc-bô".
- Tên các mục có thể khác một chút tuỳ phiên bản CapCut.

## Tạo lại bản "cho lồng tiếng"

Sửa lời hoặc mốc giờ trong `loi-thoai.srt`, rồi chạy trong thư mục `raptor3-video`:

```bash
python3 audio.py && node render.mjs --mux-only
```

`audio.py` đọc file `.srt` và hạ nền đúng theo các câu mới. Lệnh này chỉ ghép lại âm thanh, không render lại hình,
nên chạy xong trong vài giây.
