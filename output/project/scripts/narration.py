"""Kịch bản thuyết minh (nguồn duy nhất cho voiceover.py, vo_fit.py, build_edit.py).

Mỗi đoạn (section) có khung thời gian [t0, t1] khớp với hình đã render. Mỗi câu (clip) là một lần gọi
giọng VI Adam:
  say  – văn bản đọc (số viết bằng chữ để đọc đúng)
  sub  – phụ đề hiển thị; dấu "|" chia phụ đề thành nhiều dòng nối tiếp nhau
  at   – (tuỳ chọn) thời điểm sớm nhất bắt đầu câu, để khớp điểm nhấn hình/nhạc
Lời dẫn đọc liền mạch từ 0,25 s đến ~59 s, giữa các câu chỉ nghỉ ~0,15 s.
"""

SECTIONS = [
    dict(id="01_hook", t0=0.25, t1=5.30, clips=[
        dict(id="01a", at=0.25,
             say="Ngày xưa, quân Lam Sơn bá đạo như thế nào?",
             sub="Ngày xưa, quân Lam Sơn bá đạo như thế nào?"),
        dict(id="01b", at=2.95,          # ngay sau cú trống trận 2,85 s
             say="Cứ hỏi mười vạn quân Minh thì biết!",
             sub="Cứ hỏi mười vạn quân Minh thì biết!"),
    ]),
    dict(id="02_boicanh", t0=4.75, t1=15.20, clips=[
        dict(id="02a",
             say="Năm một nghìn bốn trăm hai mươi bảy, mười vạn viện binh nhà Minh do Liễu Thăng cầm đầu, ồ ạt tràn qua ải Nam Quan.",
             sub="Năm 1427, mười vạn viện binh nhà Minh do Liễu Thăng cầm đầu,|ồ ạt tràn qua ải Nam Quan."),
        dict(id="02b",
             say="Chúng quyết giải vây cho Vương Thông, đang bị nghĩa quân Lam Sơn vây chặt trong thành Đông Quan.",
             sub="Chúng quyết giải vây cho Vương Thông,|đang bị nghĩa quân Lam Sơn vây chặt trong thành Đông Quan."),
    ]),
    dict(id="03_diahinh", t0=15.05, t1=27.30, clips=[
        dict(id="03a",
             say="Nhưng muốn tới Đông Quan, chúng phải vượt ải Chi Lăng.",
             sub="Nhưng muốn tới Đông Quan,|chúng phải vượt ải Chi Lăng."),
        dict(id="03b",
             say="Một thung lũng hẹp dài chừng bốn cây số, phía tây là núi đá hiểm trở, phía đông là núi đất rừng rậm, giữa lòng là sông Thương.",
             sub="Một thung lũng hẹp dài chừng bốn cây số,|phía tây là núi đá hiểm trở, phía đông là núi đất rừng rậm,|giữa lòng là sông Thương."),
        dict(id="03c",
             say="Đoàn quân đông đảo bị kéo thành một vệt dài, không thể xoay trở.",
             sub="Đoàn quân đông đảo bị kéo thành một vệt dài,|không thể xoay trở."),
    ]),
    dict(id="04_thetran", t0=27.25, t1=40.20, clips=[
        dict(id="04a",
             say="Lê Lợi đã giăng sẵn thiên la địa võng.",
             sub="Lê Lợi đã giăng sẵn thiên la địa võng."),
        dict(id="04b",
             say="Các tướng Lê Sát, Lưu Nhân Chú đem quân tinh nhuệ phục kín hai bên sườn núi.",
             sub="Các tướng Lê Sát, Lưu Nhân Chú|đem quân tinh nhuệ phục kín hai bên sườn núi."),
        dict(id="04c",
             say="Tướng Trần Lựu giả thua, vừa đánh vừa lui, nhử giặc vào sâu trong ải.",
             sub="Tướng Trần Lựu giả thua, vừa đánh vừa lui,|nhử giặc vào sâu trong ải."),
        dict(id="04d",
             say="Liễu Thăng kiêu ngạo, dẫn hơn trăm kỵ binh lao lên trước, sa thẳng vào bẫy!",
             sub="Liễu Thăng kiêu ngạo, dẫn hơn trăm kỵ binh lao lên trước,|sa thẳng vào bẫy!"),
    ]),
    dict(id="05_trandanh", t0=40.30, t1=50.20, clips=[
        dict(id="05a", at=40.30,
             say="Hiệu lệnh vang lên! Phục binh hai bên ào ạt đổ xuống, tên bắn như mưa.",
             sub="Hiệu lệnh vang lên!|Phục binh hai bên ào ạt đổ xuống, tên bắn như mưa."),
        dict(id="05b", at=44.05,         # khớp cú nện 44,1 s và nhãn "LIỄU THĂNG TỬ TRẬN"
             say="Liễu Thăng bị chém tại núi Mã Yên!",
             sub="Liễu Thăng bị chém tại núi Mã Yên!"),
        dict(id="05c",
             say="Mất chủ tướng, quân tiên phong hoảng loạn, giẫm đạp lên nhau, tan tác giữa lối hẹp.",
             sub="Mất chủ tướng, quân tiên phong hoảng loạn,|giẫm đạp lên nhau, tan tác giữa lối hẹp."),
    ]),
    dict(id="06_ketthuc", t0=50.30, t1=59.25, clips=[
        dict(id="06a", at=50.30,
             say="Thừa thắng, nghĩa quân truy kích, diệt gọn tàn quân ở Xương Giang.",
             sub="Thừa thắng, nghĩa quân truy kích,|diệt gọn tàn quân ở Xương Giang."),
        dict(id="06b",
             say="Vương Thông ở Đông Quan buộc phải xin hòa, rút quân về nước.",
             sub="Vương Thông ở Đông Quan buộc phải xin hòa, rút quân về nước."),
        dict(id="06c",
             say="Hai mươi năm đô hộ của giặc Minh, chấm dứt từ đây!",
             sub="Hai mươi năm đô hộ của giặc Minh, chấm dứt từ đây!"),
    ]),
]

GAP = 0.15          # nghỉ giữa hai câu (giây)


def clips():
    for s in SECTIONS:
        for c in s["clips"]:
            yield s, c
