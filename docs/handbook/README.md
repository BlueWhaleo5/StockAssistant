# Tài liệu học: Giao dịch định lượng và StockAssistant

File đọc: [TaiLieu_TraderDinhLuong.pdf](TaiLieu_TraderDinhLuong.pdf).

Tài liệu gồm 15 chương và 5 phụ lục: kiến thức nền, cách từng khái niệm được dùng trong dự án, các lỗi đã gặp, bài học, bài tập chạy trên dữ liệu thật, dự án mở rộng và phần chuẩn bị phỏng vấn. Mọi số liệu lấy từ `docs/PLAN.md`, `docs/RESEARCH_PLAN.md`, `reports/research/` và kết quả chạy bài tập ngày 06/11/2026 và 17/11/2026 (Chương 14, 15, bài tập `bt11` và `bt12`).

## Cấu trúc

| Đường dẫn | Nội dung |
|---|---|
| `chapters/*.md` | Nội dung từng chương, theo thứ tự tên file |
| `exercises/bt*.py` | Lời giải các bài **[code]**; chỉ đọc dữ liệu, không ghi gì |
| `figures.py` | Số liệu và cách vẽ từng hình |
| `charts.py` | Vẽ biểu đồ SVG (cột, cột nhóm, đường, sơ đồ) |
| `style.css` | Kiểu in A4 |
| `build.py` | Dựng PDF: Markdown → HTML → Chrome/Edge → PDF có mục lục, số trang, bookmark |

## Chạy bài tập

Từ thư mục gốc dự án, bằng môi trường ảo của dự án:

```powershell
.venv\Scripts\python.exe docs\handbook\exercises\bt05_danh_gia_yeu_to.py low_vol 20
```

## Dựng lại PDF

Cần Chrome hoặc Edge và một Python có `markdown-it-py`, `pygments`, `pymupdf`, `pandas`, `pyarrow`. Các gói này không nằm trong `requirements.txt` của dự án. Trên máy hiện tại, Python hệ thống đã có đủ:

```powershell
& "C:\Program Files\Python311\python.exe" docs\handbook\build.py          # tạo TaiLieu_TraderDinhLuong.pdf
& "C:\Program Files\Python311\python.exe" docs\handbook\build.py --keep   # giữ HTML trung gian để soi lỗi
```

Cú pháp mở rộng trong chương: `:::loai Tiêu đề … :::` cho hộp ghi chú (`du-an`, `loi`, `bai-hoc`, `bai-tap`, `phong-van`, `luu-y`, `cong-thuc`) và `{{fig:ten|Chú thích}}` cho hình trong `figures.py`.

Khi kết quả dự án thay đổi (ví dụ sau 3 tháng tiền ảo), sửa chương liên quan, chạy lại bài tập để lấy số mới, rồi dựng lại PDF.
