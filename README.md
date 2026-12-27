# Personal Notes Search — Ứng dụng ghi chú cá nhân

Ứng dụng desktop đơn giản để lưu ghi chú và tìm kiếm theo tiêu đề + nội dung. Viết bằng Python với Tkinter và SQLite có sẵn — không cần cài thêm thư viện nào.

## Yêu cầu

- Python 3.10 trở lên

## Chạy ứng dụng

Mở terminal trong thư mục này và chạy:

```powershell
python gui.py
```

Nhấn **Esc** hoặc bấm nút đóng cửa sổ sẽ có hộp thoại xác nhận trước khi thoát.

- Ô tìm kiếm để tìm ghi chú; bấm **Show all** để xóa tìm kiếm và hiện tất cả.
- Form bên dưới dùng để lưu ghi chú mới.
- Bấm vào một ghi chú trong danh sách để đọc toàn bộ nội dung.
- **Edit**: đưa ghi chú đang chọn vào form → **Update note** để lưu thay đổi, hoặc **Cancel edit** để bỏ.
- **Delete**: xóa vĩnh viễn ghi chú đang chọn (có hỏi xác nhận).
- Danh sách ghi chú có thanh cuộn ngang riêng cho các tiêu đề dài.

File cơ sở dữ liệu `notes.db` được tạo tự động khi bạn mở ứng dụng lần đầu.

## Dùng bằng dòng lệnh (không bắt buộc)

Vẫn có thể dùng giao diện dòng lệnh cũ. Tạo cơ sở dữ liệu:

```powershell
python main.py init
```

Thêm ghi chú:

```powershell
python main.py add "Kế hoạch cuối tuần" "Đi thư viện và hoàn thành dự án."
```

Tìm kiếm hoặc xem danh sách ghi chú:

```powershell
python main.py search thư viện
python main.py list
```

Ứng dụng lưu ghi chú trong file `notes.db` nằm cạnh `main.py`. **Nếu ghi chú có thông tin cá nhân thì đừng chia sẻ file này cho người khác.**