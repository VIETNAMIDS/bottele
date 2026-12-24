# bottelevip

Bot Telegram đa nền tảng, dùng Python 3 và thư viện chuẩn. Bot tra hồ sơ TikTok công khai và thông tin video gồm ảnh bìa, lượt xem, tim, bình luận, chia sẻ, lưu, thời lượng và creator.

## Cấu hình

1. Trên máy chủ chứa project, chạy `php bottelevip/issue-token.php` một lần. Lưu token được in ra để cấp cho bot client. Lệnh này thay token cũ.
2. Đưa project lên HTTPS. API nằm tại `/bottelevip/tiktok-profile-api.php`.
3. Tạo `config.json` từ `config.example.json` trên máy chạy bot.
4. Điền token BotFather vào `telegram_token`, token chủ vào `owner_api_token`, URL API thật vào `api_url`.
5. Điền `OWNER/REPOSITORY` sau khi đưa thư mục lên GitHub.
6. Chạy `run.bat` trên Windows hoặc `sh run.sh` trên Linux/macOS/Android Termux.

Token gateway TikTok chỉ được dùng ở máy chủ. Không đưa token đó vào GitHub hay gửi cho người cài bot.

## Lệnh

- `/start` hoặc `/menu`: mở menu.
- `/tiktok @username`: tra hồ sơ.
- `/profile @username` hoặc `/tiktokinfo @username`: tra hồ sơ.
- `/video https://www.tiktok.com/@user/video/123`: tra thông tin video.
- Tin nhắn `tiktok @username` trong group cũng tra được mà không cần tag bot.
- `/updates on` trong chat riêng: nhận báo trước khi có bản mới được tự cài; `/updates off` để ngừng.
- `/install`: nhận `installer.py`; chạy `python installer.py` để tải bản release, nhập token Telegram, API token và URL HTTPS do admin cấp rồi khởi chạy bot.

Để bắt lệnh tin nhắn thường trong group, tắt Group Privacy của bot trong BotFather rồi thêm bot vào group.

## Cập nhật GitHub

Bot kiểm tra GitHub Releases theo khoảng thời gian trong `update_interval_seconds`. Tạo release có tag như `v0.1.1`, đồng thời cập nhật `version.json`. Bot tải source archive qua HTTPS, chỉ thay các file trong danh sách cho phép và giữ nguyên `config.json`, sau đó tự khởi động lại.

## API server token

`issue-token.php` chỉ chạy bằng CLI. Mỗi lần chạy tạo token mới và ghi vào file secrets ngoài webroot; token cũ lập tức mất hiệu lực. Endpoint giới hạn 30 tra cứu mỗi phút cho mỗi IP.
