# Tự cập nhật EXE

Phạm vi đã thống nhất: người dùng bản Windows nhận thông báo lúc mở ứng dụng, xác nhận trước khi tải và khởi động lại. Không thay đổi luồng giftcode, cấu hình hoặc lịch sử. Bản đang phát hành là 1.1 (tag b); bản đầu có updater là 1.2, cần cài thủ công một lần.

Nguồn duy nhất: latest stable release của Donut4055/wwm_code. Tên release là phiên bản số; tag chỉ định vị asset. So sánh số, bỏ qua phiên bản cũ/bằng. Không cài khi bot đang chạy hoặc đang chạy từ source.

GitHub cung cấp digest của EXE. Chữ ký Ed25519 độc lập ràng buộc phiên bản và digest với khóa công khai nhúng trong app. Không cài khi thiếu hoặc sai chữ ký. Tiến trình phụ chờ Windows nhả khóa, xác minh lại digest, thay EXE với bản sao lưu, phục hồi nếu không khởi chạy được. Không tự nâng quyền.
