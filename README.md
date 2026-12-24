# bottelevip

Bot Telegram đa nền tảng, dùng Python 3 và thư viện chuẩn. Bot tra hồ sơ TikTok công khai và thông tin video gồm ảnh bìa, lượt xem, tim, bình luận, chia sẻ, lưu, thời lượng và creator.

## Cấu hình

1. Trong bot chính, chạy `/freeapi` để lấy Free API token riêng.
2. Chạy file `installer.py` duy nhất do lệnh `/taibot` gửi. Nhập token Telegram từ BotFather cùng Free API token; bot chính gửi nút xác nhận trước khi file tải code từ GitHub.
3. Installer tải bản release, tạo `config.json` và khởi chạy bot. Token sẽ hiển thị trong terminal khi nhập; tránh chia sẻ màn hình lúc cài.
4. Chạy `run.bat` trên Windows hoặc `sh run.sh` trên Linux/macOS/Android Termux để mở lại bot sau này.

Token API được lưu trong `config.json` trên máy chạy bot; file này được `.gitignore` loại khỏi Git.

## Lệnh

- `/start` hoặc `/menu`: mở menu.
- `/tiktok @username`: tra hồ sơ.
- `/profile @username` hoặc `/tiktokinfo @username`: tra hồ sơ.
- `/video https://www.tiktok.com/@user/video/123`: tra thông tin video.
- Tin nhắn `tiktok @username` trong group cũng tra được mà không cần tag bot.
- `/updates on` trong chat riêng: nhận báo trước khi có bản mới được tự cài; `/updates off` để ngừng.
- `/version`: xem phiên bản đang chạy.
- `/apistatus` trong chat riêng: kiểm tra kết nối và token Free API.
- `/install`: nhận `installer.py`; chạy `python installer.py` để tải bản release, nhập token Telegram và Free API token rồi khởi chạy bot.
- `/taibot` trong bot chính: nhận file cài đặt.

Để bắt lệnh tin nhắn thường trong group, tắt Group Privacy của bot trong BotFather rồi thêm bot vào group.

## Xác nhận cài đặt

Installer xác minh token bot bằng Telegram `getMe`, sau đó gửi Free API token và username bot qua HTTPS tới `https://ruaxbonz.com/api/v1/free/bottelevip/install`. Máy chủ tìm Telegram user gắn với Free API token và bot chính gửi nút xác nhận. Bot token không được gửi lên máy chủ. Endpoint và callback của bot chính cần được triển khai cùng project.

## Cập nhật GitHub

Bot kiểm tra GitHub Releases theo khoảng thời gian trong `update_interval_seconds`. Tạo release có tag như `v0.1.3`, đồng thời cập nhật `version.json`. Bot tải source archive qua HTTPS, chỉ thay các file trong danh sách cho phép và giữ nguyên `config.json`, sau đó tự khởi động lại.
