# Trợ lý phân công văn — phường Bình Quới

Công cụ chạy trên máy tính của Văn phòng: tự lấy danh sách văn bản đến từ Hệ thống quản lý văn bản dùng chung của TP.HCM (QLVB), đề xuất đơn vị chủ trì, phối hợp theo chức năng nhiệm vụ, và điền sẵn hộp chuyển xử lý để Chánh Văn phòng xem lại rồi tự bấm Chuyển.

- Mọi xử lý diễn ra trên máy; công cụ không gửi nội dung công văn ra Internet, không dùng AI bên ngoài.
- Công cụ không nhập mật khẩu QLVB và không bao giờ tự bấm Chuyển.

Cách dùng, căn cứ phân công, lộ trình và giới hạn: xem [KE-HOACH.md](KE-HOACH.md).

## Cài đặt (Windows)

1. Cài Python 3.11 trở lên và Google Chrome.
2. Cài Tesseract OCR có gói tiếng Việt (`vie`) nếu cần đọc bản scan.
3. Trong thư mục này: `pip install -r requirements.txt` (không cần `playwright install`, công cụ dùng Chrome có sẵn).
4. Chạy `Khoi-dong.bat` lần đầu. Công cụ tạo lối tắt **Trợ lý phân công văn** ngoài màn hình nền; từ đó chỉ cần bấm lối tắt.

Dữ liệu (văn bản, quyết định phân công, hồ sơ Chrome) nằm trong `du_lieu/`, thư mục này không được đưa lên kho mã.

## Phát hành phiên bản mới

```
python phat_hanh.py 1.0.1 "Ghi chú thay đổi"
```
Các máy đã cài tự thấy bản mới (6 giờ một lần, hoặc khi bấm Kiểm tra phiên bản mới), kiểm tra mã SHA-256 từng tệp rồi cập nhật; giữ bản trước để quay lại. Chi tiết: mục "Cập nhật phiên bản" trong KE-HOACH.md.

## Kiểm thử

```
python kiem_thu/thu_phan.py
python kiem_thu/thu_phan.py --ban
python kiem_thu/thu_may_chu.py
python kiem_thu/thu_cap_nhat.py
```
Kiểm thử chạy trên dữ liệu tạm và công văn giả; công cụ bị chặn không được chạm QLVB thật trong lúc kiểm thử.
