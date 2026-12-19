# Trợ lý công văn — phường Bình Quới

Công cụ chạy trên máy tính của Văn phòng: tự lấy danh sách văn bản đến từ Hệ thống quản lý văn bản dùng chung của TP.HCM (QLVB), đề xuất đơn vị chủ trì, phối hợp theo chức năng nhiệm vụ, và điền sẵn hộp chuyển xử lý để Chánh Văn phòng xem lại rồi tự bấm Chuyển.

- Mọi xử lý diễn ra trên máy; công cụ không gửi nội dung công văn ra Internet, không dùng AI bên ngoài.
- Công cụ không nhập mật khẩu QLVB; chỉ bấm Chuyển trên QLVB khi bạn bật Tự chuyển và tự bấm Duyệt.
- Có đăng nhập phần mềm (tài khoản `admin`); đổi mật khẩu ở mục Đơn vị và cài đặt.

Phát triển bởi Lê Duy Khánh – Phòng HCTH BQLDA.PBQ.

Cách dùng, căn cứ phân công, lộ trình và giới hạn: xem [KE-HOACH.md](KE-HOACH.md).

## Cài đặt (Windows)

**Cách thường dùng: bộ cài.** Chạy `TroLyPhanCongVan-CaiDat-<phiên bản>.exe`, bấm Cài đặt. Không cần quyền quản trị, không cần cài Python. Chương trình vào `%LOCALAPPDATA%\Programs\TroLyPhanCongVan`, dữ liệu ở `%LOCALAPPDATA%\TroLyPhanCongVan`; có lối tắt ngoài màn hình nền, trong menu Start và thư mục Khởi động (tự bật khi đăng nhập Windows), và mục gỡ cài đặt trong Cài đặt Windows. Công cụ chạy nền, không có cửa sổ dòng lệnh; tắt bằng nút Tắt công cụ trong giao diện. Máy cần Google Chrome. Từ 1.8.0 bộ cài có sẵn Tesseract OCR (gói tiếng Việt) để đọc bản scan.

Tạo bộ cài (trên máy có mã nguồn): `pip install -r requirements.txt pyinstaller pefile`, cài Tesseract (bản UB Mannheim, có gói tiếng Việt) vào `C:\Program Files\Tesseract-OCR`, rồi `python dong_goi/dong_goi.py`; bước đóng gói chép tesseract.exe, đúng các DLL nó cần và dữ liệu tiếng Việt, tiếng Anh vào bộ cài. Kết quả ở `dong_goi/ket_qua/` (không đưa lên kho mã vì dung lượng lớn). Kiểm thử bộ cài: `python dong_goi/thu_ban_cai.py`.

**Chạy từ mã nguồn:** cài Python 3.11 trở lên, `pip install -r requirements.txt` (không cần `playwright install`, công cụ dùng Chrome có sẵn), rồi chạy `Khoi-dong.bat`. Dữ liệu khi đó nằm trong `du_lieu/`, thư mục này không được đưa lên kho mã.

## Phát hành phiên bản mới

```
python phat_hanh.py 1.0.1 "Ghi chú thay đổi"
```
Các máy đã cài tự thấy bản mới (6 giờ một lần, hoặc khi bấm Kiểm tra cập nhật ở góc trái dưới giao diện), kiểm tra mã SHA-256 từng tệp rồi cập nhật; giữ bản trước để quay lại. Chi tiết: mục "Cập nhật phiên bản" trong KE-HOACH.md.

## Kiểm thử

```
python kiem_thu/thu_phan.py
python kiem_thu/thu_phan.py --ban
python kiem_thu/thu_may_chu.py
python kiem_thu/thu_noi_dung.py
python kiem_thu/thu_cap_nhat.py
python dong_goi/thu_ban_cai.py      # sau khi đóng gói
```
Kiểm thử chạy trên dữ liệu tạm và công văn giả; công cụ bị chặn không được chạm QLVB thật trong lúc kiểm thử.
