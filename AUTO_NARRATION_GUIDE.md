# Tự động tạo thuyết minh qua GitHub Issues

Khi tạo **Issue** trong repository này:
- Tiêu đề phải bắt đầu bằng `[VOICE] `
- Người tạo Issue phải là **chủ repository** (tài khoản GitHub của bạn).
- Nội dung Issue (body) chỉ chứa **lời thuyết minh tiếng Việt**, tối đa 4096 ký tự.
- Workflow `Auto narration from ChatGPT request` tự chạy, dùng GitHub Secret `SAYDI_API_KEY`, giọng `vi-adam`.
- Khi chạy xong, vào **Actions → Auto narration from ChatGPT request → lần chạy mới nhất → Artifacts** để tải ZIP có MP3, SRT và MP4.

**Lưu ý:** Không đưa API key vào Issue. Repository công khai nên nội dung Issue có thể được người khác xem. Chỉ người sở hữu repo mới kích hoạt workflow. Nếu chưa có `assets/video.mp4`, MP4 sẽ là nền tối với phụ đề và giọng đọc. Muốn cảnh phim 3D/2D thực tế, cần tạo hoặc cung cấp video nguồn trước.

ChatGPT có thể tạo Issue bằng kết nối GitHub được cấp quyền, nhưng không tự động chạy workflow khi chỉ nhận một câu hỏi bất kỳ. Quy trình cần được kích hoạt trong lúc thực hiện yêu cầu của bạn.
