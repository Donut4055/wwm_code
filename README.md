# 🎮 Tool Tự Động Quét Màn Hình & Nhập Code Game (Auto Code Redeemer)

Công cụ tự động hóa nhận diện hình ảnh màn hình, lấy danh sách giftcode mới nhất trực tiếp từ API server, cho phép chọn các code mong muốn và tự động gõ code mô phỏng tay người vào game (DirectInput).

---

## 🌟 Điểm nổi bật & Tính năng mới

1. **Tích hợp API lấy Giftcode tự động (`wwmcodes`) & Quản lý Lịch sử Đã Nhập**:
   - Tự động kết nối tới API: `https://codes-backend-prod.wwmcodes.workers.dev/v1/codes` (kèm dự phòng `https://codes-backend.wwmcodes.workers.dev/v1/codes`).
   - **Tự động lưu & Cho phép tự chọn đánh dấu code đã nhập**:
     - Các code đã nhập sẽ được đánh dấu `🟢 Đã nhập (ngày giờ)`.
     - **Tự do đánh dấu thủ công**:
       - Bôi đen một hoặc nhiều code ➔ Bấm nút **`🟢 Đánh Dấu ĐÃ NHẬP`** hoặc bấm chuột phải chọn **"Đánh dấu là ĐÃ NHẬP"**.
       - Nếu muốn nhập lại code nào ➔ Bấm **`⚪ Đổi Thành CHƯA NHẬP`** (hoặc chuột phải chọn "Đổi thành CHƯA NHẬP").
       - Phím tắt nhanh: Chọn dòng code và nhấn phím **`M`** để chuyển nhanh trạng thái Đã nhập ⮂ Chưa nhập.
     - Tự động **BỎ CHỌN `☐`** các mã đã nhập để tránh nhập trùng.
     - Nút **`🎯 Chỉ Chọn Code Chưa Nhập`**: 1-click chọn toàn bộ những code mới bạn chưa từng dùng!
     - Tùy chọn **`[ ] Ẩn code đã nhập`**: Lọc giao diện hiển thị gọn gàng chỉ gồm code mới.
     - Có nút xem danh sách hoặc xóa lịch sử (reset) khi bạn muốn cày tài khoản/nhân vật mới.

2. **Quét Màn Hình Đa Tỷ Lệ (Computer Vision Multi-Scale)**:
   - Sử dụng **OpenCV** đối sánh mẫu đa tỷ lệ, tự động tương thích với mọi độ phân giải (1080p, 2K, 4K, 720p hoặc Windowed).
   - Tự động nhận diện nút **`Exchange Code`** ở Menu và ô nhập mã **`Please enter the redemption code...`** trong Popup.

3. **Mô Phỏng Gõ Phím Bằng Tay Qua DirectInput**:
   - Sử dụng `pydirectinput` gửi tín hiệu scancode phần cứng trực tiếp vào game DirectX/Vulkan.
   - Tự động xóa code cũ (`Ctrl + A` ➔ `Backspace`) và gõ từng ký tự với tốc độ tùy chỉnh (mặc định 35ms/phím).
   - Gửi xác nhận bằng phím `Space` hoặc click chuột trực tiếp vào nút `Confirm`.

4. **Phím Tắt Toàn Cục (Global Hotkeys)**:
   - **`F8`**: Bắt đầu nhập các code đã chọn trong danh sách
   - **`F9`**: Nhập nhanh 1 code bằng tay
   - **`F7`**: Quét thử màn hình & hiển thị ảnh phân tích
   - **`F10`**: Dừng khẩn cấp (Emergency Stop)

---

## 🚀 Hướng Dẫn Sử Dụng

### Cập nhật ứng dụng Windows

Bản 1.1 (tag `b`) chưa có updater. Để nâng lên 1.2 lần đầu, đóng app rồi thay EXE trong thư mục cũ, giữ nguyên `config.json` và `redeemed_codes.json`. Từ 1.2 app kiểm tra GitHub Releases khi mở; bạn cũng có thể bấm **Kiểm tra cập nhật**. App chỉ tải sau khi bạn đồng ý. Nếu đang nhập code, hãy kiểm tra lại sau khi hoàn tất.

**Dành cho người phát hành:** Trên máy ký, tăng `VERSION` trong `core/app_update.py`, chạy `build.bat`, sau đó chạy `python sign_release.py sign`. Tạo release stable mới trong `Donut4055/wwm_code` với **tên** trùng chính xác `VERSION` (ví dụ `1.3`), tag mới (ví dụ `v1.3`), đính kèm **cả** `dist/WWM_Code_Redeemer.exe` và `dist/WWM_Code_Redeemer.exe.sig`, rồi đặt làm latest. Không dùng lại tag `b` và không sửa tệp sau khi ký. Chữ ký này dành cho updater, không phải Authenticode/SmartScreen.

Khóa công khai `assets/release-key.bin` đi cùng source. Khóa riêng nằm **ngoài repo**, tại `%LOCALAPPDATA%\WWM-Release-Signing\key.dpapi`, được Windows DPAPI bảo vệ theo tài khoản hiện tại. Giữ bản sao lưu bảo mật và phương án khôi phục tài khoản/máy ký. Không tải khóa riêng lên GitHub. Không chạy lại `sign_release.py init` khi phát hành. Nếu mất khóa, cần phân phối thủ công một bản bootstrap có khóa mới.

### 1. Khởi động công cụ
- **Cách 1 (Chạy App .exe trực tiếp)**: Vào thư mục `dist/` và nhấp đúp vào **`WWM_Code_Redeemer.exe`** (app đã nhúng sẵn quyền Admin tự động).
- **Cách 2 (Chạy qua file .bat)**: Nhấp đúp vào file **`run.bat`**.
- **Cách 3 (Chạy dòng lệnh)**: `python main.py`.

### 2. Đóng gói lại thành app .exe khi cập nhật code
- Nhấp đúp vào **`build.bat`** để tự động đóng gói ứng dụng ra `dist/WWM_Code_Redeemer.exe`.

### 2. Chọn và nhập code từ API:
- Khi mở tool, danh sách code mới nhất từ server sẽ được tải về tự động và hiển thị trong tab **"🌐 Lấy Code Từ Server (WWM API)"**.
- Bạn có thể:
  - Chọn các code muốn nhập bằng cách click vào ô `[✓]` trên danh sách.
  - Hoặc bấm nút **"Chọn Top 10 Mới"** / **"Chọn Tất Cả"**.
- Bấm nút xanh lớn **"🚀 NHẬP CÁC CODE ĐÃ CHỌN"** (hoặc nhấn phím **`F8`**).
- Tool sẽ đếm ngược 2 giây để bạn bấm chuyển sang cửa sổ Game, sau đó sẽ tự động quét màn hình, mở popup nếu chưa mở, gõ từng code và xác nhận.

### 3. Nhập code thủ công (Tùy chọn):
- Chuyển sang tab **"⚡ Nhập Code Thủ Công"** nếu bạn có code riêng hoặc muốn nhập 1 code cụ thể (phím tắt `F9`).

---

## 📁 Cấu Trúc Mã Nguồn

```
code tool/
├── assets/                       # Mẫu ảnh nhận diện nút bấm và ô nhập game
├── core/
│   ├── api_client.py             # Kết nối & lấy dữ liệu từ codes-backend-prod.wwmcodes.workers.dev
│   ├── vision.py                 # Bộ máy quét màn hình Multi-Scale OpenCV
│   ├── controller.py             # Điều khiển chuột & bàn phím DirectInput
│   ├── config.py                 # Quản lý đọc/ghi cài đặt (config.json)
│   └── redeemer.py               # Luồng tự động nhập code
├── ui/
│   ├── main_window.py            # Giao diện chính Dark Mode với bảng chọn code
│   └── preview_window.py         # Cửa sổ xem trước kết quả quét & tọa độ
├── dist/
│   └── WWM_Code_Redeemer.exe     # Ứng dụng độc lập (.exe)
├── build.bat                     # File tự động build .exe 1-click
├── run.bat                       # File chạy nhanh 1-click trên Windows
├── main.py                       # File khởi động chính
├── test_tool.py                  # Bộ kiểm thử tự động
└── README.md                     # Hướng dẫn sử dụng
```
