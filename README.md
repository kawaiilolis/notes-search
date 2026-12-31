# Personal Notes Search — Ứng dụng ghi chú cá nhân

Ứng dụng desktop đơn giản để lưu ghi chú và tìm kiếm theo tiêu đề + nội dung. Viết bằng Python với Tkinter và SQLite có sẵn — không cần cài thêm thư viện nào.

## Yêu cầu

- Python 3.10 trở lên

## Chạy ứng dụng

Mở terminal trong thư mục này và chạy:

```powershell
python gui.py
```

Hoặc nhấp đúp **`run.bat`** để mở ứng dụng không kèm cửa sổ console (dùng `pythonw`).

## Tính năng

- **Dark theme mặc định** (kể cả thanh tiêu đề trên Windows). Nút **Light theme / Dark theme** ở góc trên phải để đổi qua lại.
- **Tìm kiếm tức thì**: gõ là lọc ngay (chờ 160 ms), không cần bấm Search.
  - Không phân biệt hoa/thường và **không dấu tiếng Việt**: `ke hoach` khớp với `Kế hoạch`, `di thu vien` khớp `đi thư viện`.
  - Nhiều từ cùng lúc: ghi chú phải chứa tất cả các từ (vd `ke hoach thu vien`).
  - `%` và `_` được hiểu đúng nghĩa đen (không còn bị coi là ký tự đại diện).
  - Từ khóa khớp trong nội dung được **tô sáng** ở khung chi tiết.
- **Show all** xóa từ khóa và hiện tất cả ghi chú; **Esc** trong ô tìm kiếm (khi đang có từ khóa) cũng xóa từ khóa.
- Danh sách ghi chú sắp xếp theo **lần cập nhật gần nhất**; tự động chọn ghi chú mới nhất (hoặc kết quả đầu tiên khi tìm kiếm).
- Danh sách dùng các **hàng có đánh số** (`01`, `02`, ...), chiều cao thoáng và **nền xen kẽ** để dễ phân biệt từng ghi chú; số thứ tự đánh lại từ `01` theo danh sách đang hiển thị.
- **Thanh cuộn ngang** trong khung Notes: cột tiêu đề tự mở rộng theo tiêu đề dài nhất nên kéo ngang là đọc được trọn tiêu đề (không bị che mất phần sau).
- Khung chi tiết hiển thị: tiêu đề (tự xuống dòng nếu dài), thời gian cập nhật, số từ, số ký tự; nút **Copy**, **Edit**, **Delete**.
- Form thêm/sửa ghi chú:
  - Giữ nguyên bộ lọc đang tìm khi sửa ghi chú; tự chọn ghi chú vừa lưu.
  - Nếu ghi chú vừa lưu không khớp bộ lọc hiện tại, bộ lọc được xóa để ghi chú hiện ra ngay.
  - Hỏi xác nhận trước khi bỏ nội dung chưa lưu (khi bấm Cancel edit, Ctrl+N, Edit ghi chú khác hoặc thoát app).
- Hộp thoại xác nhận/thông báo cùng theme (không còn hộp thoại trắng mặc định của Windows).
- Hiển thị sắc nét hơn trên màn hình tỷ lệ cao (DPI awareness trên Windows).

## Phím tắt

| Phím | Tác dụng |
| --- | --- |
| `Ctrl+F` | Chuyển tới ô tìm kiếm |
| `Ctrl+N` | Bắt đầu ghi chú mới (xóa form) |
| `Ctrl+E` | Sửa ghi chú đang chọn |
| `Ctrl+S` | Lưu / cập nhật ghi chú (trong ô Note cũng dùng được `Ctrl+Enter`) |
| `Delete` | Xóa ghi chú đang chọn (khi danh sách đang focus) |
| `F5` | Tải lại danh sách |
| `Esc` | Hủy sửa khi đang sửa (hỏi nếu đã sửa nội dung); nếu không thì thoát app (chỉ hỏi khi form còn chữ chưa lưu) |
| Nhấp đúp ghi chú | Mở ghi chú vào form để sửa |

## Dữ liệu

- File cơ sở dữ liệu `notes.db` nằm cạnh `notes_db.py`, được tạo tự động khi mở ứng dụng lần đầu.
- Schema tự nâng cấp khi mở bằng bản mới: thêm cột `created_at`, `updated_at` và giữ nguyên ghi chú cũ. Ghi chú cũ chưa có thời gian cập nhật thì phần meta chỉ hiện số từ / số ký tự.
- **Nếu ghi chú có thông tin cá nhân thì đừng chia sẻ file `notes.db` cho người khác** (file này cũng đã nằm trong `.gitignore`).

## Cấu trúc thư mục

| File | Vai trò |
| --- | --- |
| `gui.py` | Giao diện Tkinter, theme dark/light, hộp thoại, phím tắt |
| `notes_db.py` | Lớp SQLite: thêm/sửa/xóa/tìm kiếm (không dấu, nhiều từ), tô sáng từ khóa |
| `test_notes_db.py` | Test lớp CSDL |
| `test_gui.py` | Test giao diện (cửa sổ có thể thoáng hiện) |
| `run.bat` | Mở app nhanh bằng `pythonw` |
| `notes.db` | Dữ liệu ghi chú (không đưa lên git) |

> `main.py` cũ đã được bỏ. Trước đây `main.py` chứa cả lớp CSDL lẫn CLI argparse; `gui.py` import lớp CSDL từ `main.py` nên không thể xóa thẳng. Phần CSDL đã được chuyển sang `notes_db.py`, phần CLI (không dùng) đã bỏ.

## Kiểm thử

```powershell
python -m unittest test_notes_db.py
python -m unittest test_gui.py
```
