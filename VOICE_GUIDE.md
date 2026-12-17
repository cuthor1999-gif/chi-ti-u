# Voice Mine: SaydiVoice narration + MP4

Tạo file thuyết minh giọng Adam, phụ đề SRT và video MP4 qua GitHub Actions.

## Thiết lập
1. Vào **Settings → Secrets and variables → Actions → New repository secret**.
2. Tạo secret **SAYDI_API_KEY** (dán key SaydiVoice tại đây, không commit key).
3. Vào tab **Actions**, chọn **Make narrated video (SaydiVoice Adam)**, bấm **Run workflow**.
4. Dán kịch bản tiếng Việt (tối đa 4096 ký tự), giữ voice ID `vi-adam`, chọn phụ đề, rồi chạy.
5. Khi workflow hoàn tất, mở lần chạy và tải artifact **saydi-adam-video** (ZIP). Bên trong có `narration.mp3`, `subtitles.srt`, `final.mp4`.

## Cảnh quay và nhạc
- Nếu muốn video có hình ảnh thật, tải cảnh quay MP4 lên repo ở `assets/video.mp4`. Chương trình lặp hoặc cắt video theo độ dài lời đọc.
- Tuỳ chọn: tải nhạc nền ở `assets/music.mp3`. Âm lượng nhạc được trộn ở mức 10%.
- Nếu **không** có video nguồn, MP4 chỉ có **nền màu tối**, giọng đọc và phụ đề. Đây là video mẫu, **không tự tạo cảnh 3D/2D**.
- Phụ đề được chia theo câu và phân bổ thời gian ước lượng, chưa đồng bộ chính xác từng từ.
- Dự án chỉ chuẩn bị pipeline trên GitHub. ChatGPT không mặc nhiên tự chạy workflow hoặc tạo cảnh phim khi bạn yêu cầu trong chat.

Tài liệu API: https://voice.saydi.ai/docs/vi/
