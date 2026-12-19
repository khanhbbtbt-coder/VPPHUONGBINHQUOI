# Trợ lý công văn, phường Bình Quới

Cập nhật: 19/12/2026, phiên bản 1.8.3

Phát triển bởi Lê Duy Khánh, Phòng HCTH Ban QLDA ĐTXD phường Bình Quới.

## Bản 1.8.3 (19/12/2026)

- **Logo phường Bình Quới.** Logo mặc định đổi từ logo Ban QLDA sang logo của phường (tệp `logo p.bq.jpg` trên màn hình nền máy Văn phòng, cắt tròn, nền trong): góc trên bên trái, màn đăng nhập, biểu tượng trên thẻ Chrome, biểu tượng lối tắt ngoài màn hình nền (đổi theo ở lần bật công cụ kế tiếp) và biểu tượng của bộ cài.

## Bản 1.8.2 (19/12/2026)

- **Sửa lỗi chạy hai bản cùng lúc.** Trên Windows, máy chủ của các bản trước bật chế độ dùng lại cổng, nên bước "công cụ đang chạy sẵn thì không mở thêm" không bao giờ chặn được: bấm lối tắt (hoặc tự bật cùng Windows) khi công cụ đang chạy là có thêm một bản chạy song song, cùng tự lấy văn bản từ QLVB, và sau khi cập nhật bản cũ có thể vẫn trả lời trang. Ngày 19/12 máy của Văn phòng có lúc chạy song song bản 1.8.0 và 1.8.1 vì lỗi này. Từ 1.8.2 công cụ chiếm cổng độc quyền; mở thêm thì bản mới tự thoát và chỉ đưa cửa sổ đang có lên trước.

## Bản 1.8.1 (19/12/2026)

- **Tóm tắt nội dung nổi bật hơn.** Trong danh sách và ở Trang chủ, tóm tắt hiện trong dải nền vàng nhạt có vạch vàng kim bên trái và nhãn "Tóm tắt:", tới 3 dòng; trích yếu đậm hơn, tới 3 dòng. Trên phiếu xử lý, tóm tắt nằm ngay dưới trích yếu trong khung vàng riêng, chữ lớn hơn (17 điểm ảnh), có ghi số trang của văn bản.

## Bản 1.8.0 (19/12/2026): đăng nhập, Tesseract đi kèm, độ chính xác đề xuất, phân biệt bị trả lại

- **Đăng nhập phần mềm.** Mở công cụ là gặp màn đăng nhập (nền là phối cảnh quy hoạch Khu đô thị mới Bình Quới – Thanh Đa). Tài khoản mặc định `admin`, mật khẩu mặc định do Chánh Văn phòng chọn (giống nhau trên mọi máy cài bản này, nên đổi ngay sau lần đăng nhập đầu).
  - Đổi mật khẩu, đăng xuất: mục **Đơn vị và cài đặt → Tài khoản đăng nhập**, hoặc nút **Đăng xuất** ở góc trái dưới. Mật khẩu mới cần ít nhất 8 ký tự, có cả chữ và số.
  - Đăng nhập giữ 12 giờ; cập nhật phần mềm, khởi động lại không phải đăng nhập lại. Nhập sai 5 lần liền thì khóa 30 giây, sai tiếp khóa lâu hơn (tối đa 15 phút).
  - Mật khẩu lưu dạng băm (PBKDF2-SHA256 có muối) trong `du_lieu/cau_hinh/tai_khoan.json`; mã nguồn không chứa mật khẩu. **Quên mật khẩu:** tắt công cụ, xóa tệp `tai_khoan.json` đó, bật lại là quay về mật khẩu mặc định.
  - Đăng nhập chỉ bảo vệ giao diện công cụ. Cửa sổ Chrome có phiên QLVB đã đăng nhập vẫn mở được bởi người ngồi ở máy, nên vẫn cần khóa màn hình Windows khi rời chỗ.
- **Tesseract đi kèm bộ cài.** Bộ cài 1.8.0 có sẵn bộ nhận chữ Tesseract (29 MB, giấy phép Apache 2.0, gói tiếng Việt và tiếng Anh), không cần cài riêng. Máy chỉ cập nhật qua nút **Kiểm tra cập nhật** thì vẫn dùng Tesseract đã cài sẵn trên máy (nếu có); muốn có bản đi kèm thì chạy bộ cài 1.8.0.
- **Đọc bản scan tới 30 trang** (trước là 6), nhận chữ 2 trang cùng lúc. Văn bản dài hơn 30 trang scan thì phiếu ghi "Mới đọc 30/n trang".
- **Độ chính xác đề xuất** (mục mới ở cột trái, và thẻ ở Trang chủ): so đơn vị chủ trì công cụ đề xuất với đơn vị bạn chọn khi duyệt. Có tỷ lệ đúng, đúng cả phối hợp, theo từng đơn vị được đề xuất (kèm đơn vị bạn thường đổi sang), theo tuần (8 tuần), theo mức tin cậy (Rõ, Cần xem lại, Chưa đủ căn cứ) và 20 lần đổi đơn vị gần nhất (bấm để mở phiếu).
- **Phân biệt bị trả lại, thu hồi với đã chuyển.** Khi một văn bản rời danh sách chờ xử lý, công cụ đọc thêm hai mục của QLVB là **Văn bản đến trả lại** và **Văn bản đến đã xử lý** (tối đa 6 trang, 50 dòng một trang), so theo số ký hiệu và trích yếu:
  - có trong **Trả lại**: văn bản sang nhóm **Bị trả lại, thu hồi**, không tính là đã chuyển;
  - có trong **Đã xử lý**: phiếu ghi đã đối chiếu, xác nhận đã xử lý trên QLVB;
  - công cụ tự chuyển và QLVB báo thành công: xác nhận ngay, không cần tra;
  - không thấy ở đâu sau 3 lần lấy: nhóm **Chưa rõ đã chuyển** (có thể bị nơi gửi thu hồi, hoặc nằm ngoài 6 trang đầu của mục Đã xử lý); bạn kiểm tra trên QLVB;
  - văn bản đã chuyển mà quay lại danh sách chờ xử lý: nhóm **Bị trả về, duyệt lại**, phiếu ghi quyết định trước đó.
  - Excel ghi rõ từng trường hợp ở cột "Đã chuyển trên QLVB".
- **Sửa lỗi số ký hiệu.** Danh sách QLVB có cột "Số đến" đứng trước "Số ký hiệu"; các bản trước lấy nhầm số đến làm số ký hiệu, nên giao diện và Excel hiện số đến, và quy tắc đề xuất theo ký hiệu nơi ban hành (ví dụ SNV là Sở Nội vụ) không chạy. Nay lấy đúng cột Số ký hiệu; văn bản cũ được sửa số ở lần lấy kế tiếp, không sinh văn bản trùng (đã thử trên QLVB thật: 57/57 văn bản cũ nhận đúng).
- **Logo.** Mục **Đơn vị và cài đặt → Logo** cho chọn ảnh logo khác (PNG, JPG, WEBP); ảnh được chuẩn hóa thành ảnh vuông, lưu trên máy, cập nhật không đổi lại. Từ 1.8.3 logo mặc định là logo phường Bình Quới.
- **Chân trang** ghi "Phát triển bởi Lê Duy Khánh – Phòng HCTH BQLDA.PBQ" ở cột trái và màn đăng nhập.

## Bản 1.7.1 (19/12/2026)

- Sửa bước tự chuyển: nút Chuyển thật trong hộp chuyển của QLVB là `#btnActionChuyenXuLy`, nhãn "Chuyển", gọi `chuyentiepClick('0')`. Ở bản 1.7.0 công cụ không nhận ra nút này nên luôn dừng an toàn, chưa chuyển văn bản nào.
- Đã thử trên QLVB thật ở chế độ chặn gửi (mọi yêu cầu mạng bị chặn ngay trước khi bấm): chọn đúng 1 xử lý chính, 1 phối hợp, ý kiến khớp, bấm đúng nút Chuyển, đúng 1 yêu cầu gửi bị chặn; không văn bản nào được chuyển.

## Bản 1.7.0 (19/12/2026): chuông, bản tin đầu ngày, tự chuyển trên QLVB

- **Nút chuông** cạnh logo: số đỏ là số văn bản mới chưa xem; có văn bản mới thì chuông rung, kêu (tắt được) và báo trên màn hình Windows nếu bạn cho phép. Bấm chuông xem danh sách văn bản mới, bấm một văn bản là mở phiếu xử lý.
- **Bản tin đầu ngày**: lần đầu mở công cụ mỗi ngày (từ 6 giờ sáng) tự hiện bảng: số văn bản quá hạn, đến hạn hôm nay và 3 ngày tới, khẩn, đã chuyển cần đôn đốc (theo từng đơn vị), kèm danh sách văn bản gấp xếp theo hạn. Mở lại bằng nút **Bản tin đầu ngày** ở Trang chủ hoặc trong bảng chuông.
- **Tự chuyển trên QLVB khi duyệt** (mục Đơn vị và cài đặt, mặc định TẮT): khi bật, nút Duyệt thành **Duyệt và chuyển**; duyệt xong (kể cả Duyệt theo đề xuất, Giao chủ trì) công cụ chuyển lần lượt từng văn bản trên QLVB cho người nhận đã gắn với đơn vị chủ trì, phối hợp, kèm ý kiến chuyển.
  - Trước khi bấm Chuyển, công cụ kiểm tra hộp chuyển: đúng một xử lý chính, đúng danh sách phối hợp, ý kiến khớp quyết định, đúng một nút Chuyển. Sai một điều là dừng, để hộp đã điền ở thẻ Điền sẵn cho bạn xem.
  - Chỉ coi là đã chuyển khi QLVB trả lời thành công ("Thực hiện thành công!"); khi đó văn bản sang **Đã chuyển** và phiếu ghi giờ chuyển. QLVB từ chối (ví dụ văn bản KPI cần hạn xử lý) thì phiếu ghi đúng lời QLVB báo.
  - Đơn vị chưa gắn **Người nhận trên QLVB** thì không chuyển, phiếu báo rõ đơn vị nào thiếu.
  - Văn bản đã duyệt mà chưa chuyển có nút **Chuyển trên QLVB** để chuyển bằng một lần bấm.
  - Chuyển rồi thì công cụ không thu hồi được; muốn thu hồi phải làm trên QLVB.
  - Bước bấm Chuyển đã thử trên QLVB thật ở chế độ chặn gửi (bản 1.7.1). Lần chuyển thật đầu tiên là của bạn: nên duyệt một văn bản và xem kết quả trên QLVB.

## Bản 1.6.0 (19/12/2026): tự đọc nội dung văn bản

- Sau mỗi lần lấy danh sách, công cụ **tự mở từng văn bản mới trên thẻ đọc riêng của QLVB, lấy tệp PDF đang hiện trong khung xem và đọc nội dung ngay trên máy** (bản scan thì nhận chữ bằng Tesseract). Mỗi lần đọc tối đa 15 văn bản hoặc 5 phút, văn bản chờ duyệt và mới nhất trước; phần còn lại đọc ở lần lấy sau. Thử thật trên QLVB: 3/3 văn bản, khoảng 14 giây một văn bản (bản scan 8 trang lâu nhất).
- Mỗi văn bản có **Tóm tắt nội dung** (2 đến 3 câu nói văn bản yêu cầu gì, ai làm, khi nào), hiện ngay dưới trích yếu trong danh sách và trên phiếu xử lý; **việc cần làm**, **câu nêu hạn**, hạn lấy từ nội dung khi danh sách QLVB không ghi hạn; ô tìm kiếm tìm được cả trong tóm tắt.
- **Đề xuất đơn vị dùng nội dung**: từ khóa nằm trong tóm tắt và việc cần làm được tính gần bằng từ khóa trong trích yếu.
- Tóm tắt là trích câu từ văn bản theo quy tắc, không dùng AI; nội dung và tệp chỉ lưu trên máy. Văn bản có dấu mật: không lưu tệp, không lưu nội dung.
- Lưu ý: công cụ mở chi tiết văn bản như khi bạn bấm xem, nên QLVB có thể ghi nhận văn bản đã được xem. Công cụ không bấm Chuyển, Lưu ý kiến hay nút nào khác.

## Bản 1.5.0 (19/12/2026)

- **Đổi tên thành Trợ lý công văn**: tiêu đề và tên cạnh logo trên giao diện, lối tắt ngoài màn hình nền, trong menu Start và thư mục Khởi động, tên trong mục gỡ cài đặt của Windows, tệp cài (`TroLyCongVan-CaiDat-<phiên bản>.exe`). Máy đã cài bản cũ tự đổi lối tắt và tên trong mục gỡ cài đặt ngay khi chạy bản 1.5.0.
- Giữ nguyên mã nội bộ `TroLyPhanCongVan` (thư mục chương trình, thư mục dữ liệu, tệp .exe, khóa đăng ký) để không mất dữ liệu và không hỏng đường cập nhật. Tên này chỉ thấy trong Trình quản lý tác vụ.

## Bản 1.4.0 (19/12/2026)

- **Màu giao diện**: nút **Màu** ở góc trái dưới (hoặc phím `M`, hoặc mục Đơn vị và cài đặt) chọn một trong năm bộ màu: Xanh mực (mặc định), Xanh lục, Nâu gỗ, Xám than, Tối. Lựa chọn được nhớ trên máy này.
- Sửa lỗi giao diện chưa đổi sau khi cài bản mới: khi bật lại, công cụ đưa thẻ công cụ cũ lên trước mà không tải lại, nên vẫn hiện giao diện cũ. Nay mỗi lần khởi động, công cụ thay thẻ cũ bằng thẻ mới.

## Bản 1.3.0 (19/12/2026, sau phản hồi sáng nay)

- **Mất kết nối với công cụ**: nguyên nhân là bản cài 1.2.0 chạy kèm một cửa sổ dòng lệnh thu nhỏ, đóng cửa sổ đó là tắt máy chủ (nhật ký trên máy dừng lúc 08:32). Từ 1.3.0 công cụ **chạy nền, không có cửa sổ dòng lệnh**; muốn tắt thì bấm **Tắt công cụ** ở góc trái dưới. Nếu công cụ bị tắt hoặc đang khởi động lại, trang hiện thanh đỏ **Mất kết nối với công cụ** và **tự kết nối lại** khi công cụ chạy, không cần tải lại trang. Lỗi bất ngờ được ghi vào `loi.txt` trong thư mục dữ liệu.
- **Nút cập nhật luôn hiện** ở góc trái dưới: **Kiểm tra cập nhật**, khi có bản mới đổi thành **Cập nhật lên x.y.z** (màu vàng). Trang chủ có thẻ **Phần mềm** với cùng nút đó.
- **Bấm logo về Trang chủ** (hoặc phím `H`). Trang chủ cho biết số văn bản chờ duyệt, những văn bản khẩn, quá hạn, chờ chuyển, cần đôn đốc (bấm vào là mở đúng nhóm), danh sách **Cần xử lý trước**, bảng **Theo đơn vị**, trạng thái kết nối QLVB.
- **Giao diện mới**: cột điều hướng màu mực xanh có logo; nhóm văn bản nằm ngay dưới mục Hàng chờ; **Phiếu xử lý văn bản đến** trình bày như tờ phiếu giấy, có dấu đỏ **Đã duyệt** / **Đã chuyển** kèm ngày.
- Bộ cài mới tự bật công cụ khi đăng nhập Windows (tắt được ở **Đơn vị và cài đặt**).

Máy đang dùng bản cài 1.2.0 sẽ thấy thanh **Có phiên bản mới 1.3.0** khoảng 20 giây sau khi mở công cụ; bấm **Cập nhật ngay** là xong, không cần cài lại. Bản cài 1.3.0 (tệp trên màn hình nền) chỉ cần cho máy mới.

## 0. Báo cáo đêm 18–19/12/2026 và việc cần làm sáng nay

### Việc bạn làm sáng nay (khoảng 5 phút)

1. Bấm đúp tệp **`C:\Users\Admin\Desktop\TroLyPhanCongVan-CaiDat-1.2.0.exe`** (146 MB), bấm **Cài đặt**, rồi **Mở công cụ**. Không cần quyền quản trị.
   - Nếu Windows hiện "Windows protected your PC": bấm **More info → Run anyway**. Tệp chưa có chữ ký số nên Windows chưa nhận diện được nhà phát hành.
   - Nếu phần mềm diệt virus chặn: tệp đóng gói bằng PyInstaller đôi khi bị nhận nhầm; cho phép tệp này hoặc nhờ người phụ trách CNTT kiểm tra.
2. Trong cửa sổ Chrome của công cụ, **đăng nhập QLVB** (tài khoản, mật khẩu, mã xác nhận do bạn nhập).
3. Từ đó dùng lối tắt **Trợ lý công văn** ngoài màn hình nền hoặc trong menu Start.

Bản cài là bản dùng chính thức từ nay. Bản chạy thử lâu nay (trong thư mục làm việc của phiên Claude) đã được tắt để bộ cài không bị chặn; lối tắt ngoài màn hình nền sẽ được bộ cài thay bằng lối tắt của bản cài.

Bản cài bắt đầu với **dữ liệu trống**: 57 văn bản thử lấy bằng tài khoản Ban, các quyết định thử và danh sách người nhận đã đọc không được chép sang (chúng là dữ liệu thử). Công cụ sẽ tự lấy lại danh sách chờ xử lý ngay sau khi bạn đăng nhập QLVB.

### Đã làm trong đêm

| Việc | Kết quả |
|---|---|
| Thiết kế lại giao diện (bản 1.1.0) | Hàng chờ ba cột, Phiếu xử lý văn bản đến, chọn nhiều để giao hàng loạt, phím tắt, Duyệt và điền sẵn |
| Bộ cài Windows (bản 1.2.0) | Một tệp .exe chứa sẵn Python và thư viện; máy ở phường không cần cài Python. Lối tắt màn hình nền và menu Start, mục gỡ cài đặt trong Cài đặt Windows (gỡ có hỏi giữ hay xóa dữ liệu) |
| Nhóm **Đôn đốc** | Văn bản đã chuyển mà hạn còn tới 3 ngày hoặc đã quá hạn, kèm câu nhắc đôn đốc đơn vị chủ trì |
| Trang **Thống kê** trong Excel | Theo từng đơn vị: số văn bản chủ trì, phối hợp, có hạn, đã quá hạn, đã chuyển; dòng tổng |
| Phát hành lên GitHub | Nhãn v1.0.0, v1.1.0, v1.2.0; bản cài sẽ tự thấy các bản sau |

### Lỗi tìm thấy và đã sửa trong đêm

- Gỡ cài đặt không xóa được thư mục chương trình: lệnh xóa truyền cho cmd.exe bị Python chèn `\"` mà cmd không hiểu. Đã đổi cách gọi và thử lại trên đường dẫn có dấu cách, chữ có dấu.
- Bộ cài bản đầu gặp lỗi in tiếng Việt khi không có cửa sổ dòng lệnh và để lại hộp lỗi treo; nay lỗi được ghi ra `%TEMP%\TroLyPhanCongVan-CaiDat.log` và báo bằng hộp thoại rồi thoát.
- Tiến trình canh chừng sau cập nhật (từ bản 1.0.0): không đợi bản cũ thoát hẳn, và tính thời gian chờ theo số lần thử thay vì theo đồng hồ.
- Ba bài kiểm thử viết cứng số phiên bản nên hỏng khi phát hành bản mới; nay tính theo phiên bản thật, và công cụ phát hành chạy cả kiểm thử cập nhật.

### Kiểm thử cuối cùng (bản 1.2.0)

- Phân đơn vị: 30/30 (phường), 16/16 (Ban). Máy chủ: 39/39. Cập nhật: 14/14.
- Bộ cài, chạy thật trong thư mục tạm: 16/16, gồm cài, tạo lối tắt tên có dấu, ghi mục gỡ cài đặt (khóa thử, đã xóa), bản đã cài đọc PDF và DOCX, xuất Excel, tự lấy từ trang giả, **tự cập nhật lên bản giả 1.2.1 rồi quay lại**, gỡ cài đặt giữ và xóa dữ liệu, từ chối cài đè vào thư mục lạ.
- Chưa thử được: cửa sổ cài đặt (giao diện Tk) khi bấm đúp, vì cần người bấm; phần đó dùng chung hàm cài đặt đã thử.

### Còn lại, cần bạn hoặc tài khoản phường

- **Gắn người nhận QLVB theo tài khoản UBND phường** (mục Đơn vị và cài đặt) sau khi đăng nhập bằng tài khoản phường; tài khoản Ban chỉ thấy cá nhân trong Ban.
- Ô **liên thông nội bộ** trong hộp chuyển: chưa làm, cần tài khoản phường để xem cấu trúc.
- **Xác nhận nhiệm vụ 11 đơn vị**, nhất là 7 đầu mối đang dùng từ khóa đặt tạm.
- ~~Tesseract không có trong bộ cài~~: từ 1.8.0 đã đi kèm bộ cài.
- Bật **xác thực hai lớp** cho tài khoản GitHub khanhbbtbt-coder: ai nắm tài khoản là phát hành được bản cập nhật cho mọi máy đã cài.
- Hỏi người phụ trách CNTT phường trước khi cài trên máy cơ quan (Công văn 356 không cho cài phần mềm ngoài danh mục được duyệt).

Trong đêm, tôi không đăng nhập QLVB, không bấm Chuyển hay nút gửi nào trên QLVB, không đọc nội dung công văn thật và không tải mã lạ về máy; thứ duy nhất tải về là PyInstaller (đã được bạn cho phép) cùng các gói phụ của nó, trong đó có setuptools.

## 1. Nguyên tắc

1. **Chánh Văn phòng quyết định.** Công cụ đề xuất và nêu lý do. Không văn bản nào được chuyển nếu bạn chưa duyệt.
2. **Nội dung công văn không rời khỏi máy.** Mục 2 Công văn 356-CV/ĐU ngày 14/9/2026 của Đảng ủy phường cấm dùng AI, chatbot, dịch vụ trực tuyến để xử lý tài liệu có bí mật nhà nước "hoặc thông tin chưa được phép công khai". Công cụ đọc QLVB ngay trên máy, không gọi AI bên ngoài.
3. **Không chắc thì nói không chắc.** Văn bản khớp nhiều đơn vị hoặc không khớp đơn vị nào được xếp riêng để bạn xem.

## 2. Cách dùng: một nút

Bấm lối tắt **Trợ lý công văn** ngoài màn hình nền. Công cụ:

1. bật máy chủ nội bộ, chạy nền (tắt bằng nút **Tắt công cụ** ở góc trái dưới của giao diện);
2. mở một cửa sổ Chrome riêng gồm thẻ QLVB và thẻ công cụ;
3. cứ 10 phút (đổi được: 5 đến 60 phút) tự lấy danh sách văn bản chờ xử lý, và lấy ngay khi bạn bấm **Lấy văn bản mới**. Việc đọc diễn ra trên **một thẻ QLVB riêng của công cụ**; thẻ QLVB bạn đang làm việc không bị đụng tới;
4. chấm đề xuất đơn vị chủ trì, phối hợp; văn bản mới hiện ngay ở mục Hàng chờ, kèm thông báo trên màn hình nếu bạn bấm **Bật thông báo**;
5. đọc nội dung văn bản mới (tóm tắt, việc cần làm, hạn), kể cả bản scan;
6. đối chiếu với số trên menu QLVB. Khi đọc đủ, văn bản bạn đã duyệt mà không còn trong danh sách chờ xử lý sang **Đã chuyển**; văn bản chưa duyệt mà biến mất sang **Xử lý ngoài công cụ**; rồi tra mục **Trả lại** và **Đã xử lý** của QLVB để biết chắc (xem bản 1.8.0 ở trên). Văn bản quay lại danh sách chờ thì về chờ duyệt.

Muốn công cụ tự bật khi đăng nhập Windows: mục **Đơn vị và cài đặt**, phần **Tự động và phiên bản**.

Việc bạn phải làm bằng tay: **đăng nhập phần mềm** (mỗi 12 giờ) và **đăng nhập QLVB** khi công cụ báo "QLVB đang chờ đăng nhập". Tài khoản, mật khẩu và mã xác nhận QLVB là của bạn, công cụ không nhập thay.

Mở công cụ là vào **Trang chủ** (bấm logo để quay lại bất cứ lúc nào). Màn hình **Hàng chờ** gồm: các nhóm văn bản ngay dưới mục Hàng chờ ở cột trái (chờ duyệt, khẩn, quá hạn, theo đơn vị đề xuất, đã quyết định), danh sách văn bản ở giữa (sắp xếp theo hạn, ngày nhận hoặc nơi gửi) và **Phiếu xử lý văn bản đến** bên phải. Trích yếu hiện bằng phông của văn bản hành chính để dễ đọc như bản giấy.

Xử lý nhiều văn bản một lần: tích ô ở đầu dòng (hoặc bấm **Chọn các mục khớp rõ**), rồi **Duyệt theo đề xuất** hoặc **Giao chủ trì cho** một đơn vị.

Phím tắt (bấm `?` để xem): `H` về trang chủ, `↑` `↓` đổi văn bản, `1` đến `9` chọn đơn vị chủ trì, `Ctrl+Enter` duyệt, `X` đánh dấu chọn, `/` tìm, `Esc` bỏ chọn. Nút **Duyệt và điền sẵn** duyệt rồi mở luôn hộp chuyển trên QLVB.

Sau khi duyệt: bấm **Chép ý kiến**, dán vào ô ý kiến khi chuyển trên QLVB. Không cần bấm **Đã chuyển trên QLVB** nữa: lần tự lấy kế tiếp công cụ tự nhận biết. Cuối ngày bấm **Xuất Excel**.

### Điền sẵn trên QLVB

Ở văn bản đã duyệt, bấm **Điền sẵn trên QLVB**. Công cụ mở hộp **Chuyển xử lý** của văn bản đó ở thẻ **Điền sẵn** trong cửa sổ Chrome của công cụ, rồi:
- chọn người nhận đã gắn với đơn vị chủ trì vào cột **xử lý chính**, các đơn vị phối hợp vào cột **phối hợp**;
- ghi ý kiến chuyển (có hạn, nếu có) vào ô ý kiến;
- **dừng lại**. Bạn xem lại và **tự bấm Chuyển**. Ở chế độ Điền sẵn, công cụ không bấm Chuyển hay Lưu ý kiến. Muốn công cụ bấm Chuyển luôn khi duyệt thì bật **Tự chuyển trên QLVB khi duyệt** (bản 1.7.0).

Thiết lập một lần: lần đầu bấm Điền sẵn, công cụ đọc danh sách người nhận trong hộp chuyển của tài khoản đang dùng. Vào mục **Đơn vị và cài đặt**, ở mỗi đơn vị chọn **Người nhận trên QLVB** tương ứng rồi bấm **Lưu thay đổi**. Đơn vị chưa gắn thì lần đó bạn chọn tay.

Danh sách người nhận **phụ thuộc tài khoản QLVB**. Tài khoản Ban hiện chỉ thấy chính Ban và 13 cá nhân trong Ban, không thấy các phòng của phường. Khi đổi sang tài khoản UBND phường, bấm Điền sẵn một lần để công cụ đọc danh sách mới, rồi gắn lại.

Chưa làm: chọn đơn vị qua ô **liên thông nội bộ** (ô tìm kiếm riêng trong hộp chuyển), vì tài khoản Ban không có dữ liệu ở đó để thử. Cần làm khi dùng tài khoản phường nếu các phòng của phường nằm ở mục này.

Trên QLVB, công cụ: điều hướng danh sách (bấm menu Văn bản đến chờ xử lý, Văn bản đến trả lại, Văn bản đến đã xử lý, chọn số dòng mỗi trang, bấm số trang); mở xem văn bản mới để đọc tệp (từ 1.6.0); mở hộp chuyển khi Điền sẵn; bấm Chuyển chỉ khi bạn bật Tự chuyển và bấm Duyệt (từ 1.7.0). Nó không sửa, không xóa, không trả lại văn bản nào.

### Cập nhật phiên bản

Góc trái dưới của giao diện luôn có phiên bản đang dùng và nút **Kiểm tra cập nhật** (có bản mới thì thành **Cập nhật lên x.y.z**). Mục **Đơn vị và cài đặt → Tự động và phiên bản** có thêm **Quay lại phiên bản trước**. Công cụ tự kiểm tra 6 giờ một lần (tắt được). Khi có bản mới, đầu trang hiện thanh **Có phiên bản mới… Cập nhật ngay**.

Cách cập nhật an toàn:
- chỉ đọc tệp công khai trên kho GitHub của công cụ; không gửi văn bản, quyết định hay cấu hình nào của bạn;
- chỉ tải các tệp chương trình ghi trong bản kê `cap_nhat.json`; không bao giờ đụng thư mục dữ liệu;
- mỗi tệp phải khớp mã SHA-256 trong bản kê, tệp Python phải đúng cú pháp; sai một tệp là không cập nhật gì;
- giữ bản đang dùng để **quay lại**; nếu bản mới không khởi động được trong 60 giây, **tiến trình canh chừng tự khôi phục bản trước** và báo lại.

Điều kiện: kho GitHub phải để **công khai** (bản cài không có mật khẩu GitHub). Ai giữ tài khoản `khanhbbtbt-coder` cũng phát hành được bản cập nhật cho mọi máy đã cài, nên tài khoản này cần **bật xác thực hai lớp**.

Phát hành bản mới (trên máy có mã nguồn và đã đăng nhập GitHub): `python phat_hanh.py 1.0.1 "Ghi chú thay đổi"`. Lệnh chạy kiểm thử, ghi số phiên bản, tạo bản kê, commit, gắn nhãn `v1.0.1` và đẩy lên GitHub. Bản cần thư viện mới thì thêm `--ban-cai-toi-thieu <bản bộ cài>`; máy cũ sẽ được báo tải bộ cài mới thay vì tự cập nhật.

Dữ liệu và cấu hình của bạn nằm riêng (`du_lieu/`, trong đó `du_lieu/cau_hinh/` là cấu hình đã sửa). Bản cập nhật chỉ thay cấu hình mặc định trong `cau_hinh/`, không ghi đè cấu hình của bạn. Bản cài đặt để dữ liệu ở `%LOCALAPPDATA%\TroLyPhanCongVan`.

## 3. Hồ sơ

| Hồ sơ | Đơn vị nhận | Căn cứ |
|---|---|---|
| **UBND phường Bình Quới** (mặc định) | Văn phòng HĐND và UBND, P. KTHTĐT, P. VHXH, Ban QLDA, TT PVHCC, TT CƯDVC, Trạm Y tế, Công an, BCH Quân sự, các trường, MTTQ | Điều 15 NĐ 150/2025 (sửa bởi NĐ 370/2025); QĐ 565/QĐ-UBND ngày 07/5/2026; bảy đầu mối cuối dùng từ khóa đặt tạm |
| Ban QLDA ĐTXD phường (phụ) | P. HCTH, P. KH-TC, P. QLCTXD, P. BT&PTQĐ | QĐ 08/QĐ-BQLDA-HCTH ngày 28/5/2026 |

Đổi hồ sơ ở mục **Đơn vị và cài đặt**. Mỗi hồ sơ có danh sách văn bản, từ khóa và tiền lệ riêng (`du_lieu/phuong`, `du_lieu/ban`). Tài khoản QLVB đăng nhập trong cửa sổ Chrome phải là của đơn vị đúng với hồ sơ.

Hiện đang thử bằng **tài khoản QLVB của Ban**, nhưng chấm theo đơn vị của phường. Khi chuyển sang tài khoản UBND phường: đăng xuất tài khoản Ban trong cửa sổ Chrome của công cụ, đăng nhập tài khoản phường; nên xóa 57 văn bản thử để danh sách và tiền lệ chỉ còn văn bản của phường.

## 4. Lộ trình

| Bước | Việc | Điều kiện để qua bước sau |
|---|---|---|
| 1. Chạy song song, 5 ngày làm việc | Vẫn phân như cũ, đồng thời xem đề xuất của công cụ | Đếm số đề xuất phải sửa, nhất là nhóm "rõ" |
| 2. Chỉnh từ khóa | Sửa ở mục Đơn vị và cài đặt; xác nhận nhiệm vụ của 7 đầu mối đang đặt tạm | Nhóm "rõ" gần như không phải sửa |
| 3. Chuyển sang tài khoản UBND phường | Dùng hằng ngày | Ổn định 2 tuần |
| 4. Điền sẵn trên QLVB | Đã làm và thử trên hộp chuyển thật ngày 19/12/2026 (chế độ chặn gửi). Còn: gắn người nhận theo tài khoản phường; ô liên thông nội bộ | Có tài khoản UBND phường |
| 5. API chính thức | Xin đơn vị vận hành QLVB cấp API hoặc xác nhận cách đọc hiện tại | Văn bản đồng ý của đơn vị vận hành và người phụ trách CNTT phường |

## 5. Giới hạn cần biết

- **Phần mềm, cấu hình mới trên máy cơ quan:** công cụ cần Python, gói Playwright, và mở Chrome có cổng gỡ lỗi (chỉ nghe trên máy này). Các thứ này nằm ngoài danh mục phần mềm được duyệt theo Công văn 356, nên cần ý kiến người phụ trách CNTT phường trước khi dùng chính thức.
- **Cổng gỡ lỗi của Chrome (9222)** chỉ nghe trên máy này, nhưng bất kỳ chương trình nào đang chạy trên máy cũng điều khiển được cửa sổ Chrome đó, trong đó có phiên QLVB đã đăng nhập. Không cài phần mềm lạ lên máy chạy công cụ.
- Phân biệt bị trả lại với đã chuyển dựa vào mục **Trả lại** và **Đã xử lý** của QLVB, chỉ đọc 6 trang đầu (300 dòng) của mỗi mục. Văn bản bị thu hồi hẳn có thể không nằm ở mục nào; khi đó công cụ chỉ báo **Chưa rõ đã chuyển**, không kết luận.
- **QLVB đổi giao diện** thì cách đọc có thể hỏng; công cụ sẽ báo "Không tìm thấy danh sách". Chạy `python ket_noi_qlvb.py --cau-truc` để xem nó còn nhận đúng cột không (lệnh này không in nội dung).
- Danh sách QLVB **không có cột độ mật**, nên công cụ không tự loại được văn bản mật.
- Nội dung văn bản được đọc ở lần lấy sau khi văn bản xuất hiện (tối đa 15 văn bản hoặc 5 phút một lần); văn bản không có tệp xem được trên QLVB thì chỉ có trích yếu.
- Bản scan có thể đọc sai số, ngày, tên riêng; đọc tối đa 30 trang scan đầu.
- Mật khẩu mặc định giống nhau trên mọi máy cài bản 1.8.0: đổi ngay sau lần đầu đăng nhập. Ai xóa được tệp `tai_khoan.json` trên máy thì đặt lại được mật khẩu, nên đăng nhập chỉ chặn người ngồi vào máy đang mở sẵn, không thay cho mật khẩu Windows.
- Dữ liệu trong `du_lieu` không mã hóa. Máy cần mật khẩu Windows và khóa màn hình khi rời chỗ.

## 6. Đã kiểm thử

- Điền sẵn trên hộp chuyển thật (tài khoản Ban, văn bản đã duyệt, hàm gửi bị vô hiệu hóa trong lúc thử): đọc được 14 người nhận; chọn đúng 1 xử lý chính, 1 phối hợp, ghi đúng ý kiến; hàm gửi bị gọi 0 lần; thẻ thử đã đóng.
- Khi kiểm thử, công cụ bị chặn không được lấy văn bản hay điền sẵn trên QLVB thật, kể cả khi cửa sổ Chrome thật đang mở.
- (Bản 1.2.0) 14 mục kiểm thử cập nhật trên bản sao chương trình và GitHub giả: tệp bị sửa, đường dẫn nguy hiểm, tệp lỗi cú pháp bị từ chối mà không đổi gì; cập nhật qua máy chủ tự khởi động lại lên đúng bản; quay lại; bản mới hỏng thì canh chừng tự khôi phục: đạt cả 14.
- Kiểm thử máy chủ bản 1.8.0 (công văn giả, trang QLVB giả): 77 mục, gồm đăng nhập (chặn khi chưa đăng nhập, sai mật khẩu, khóa sau 5 lần sai, phiên lưu dạng băm, đổi mật khẩu, đăng xuất), đối chiếu Trả lại, Đã xử lý, chưa rõ, bị trả về, sửa số ký hiệu không sinh trùng, thống kê độ chính xác, logo riêng, cùng các mục cũ (điền sẵn bị chặn khi kiểm thử, tự chuyển giả, tự lấy, học theo nơi gửi, cài đặt, đổi hồ sơ).
- Kiểm thử đọc nội dung: 17 mục, gồm bản scan 9 trang đọc đủ, đúng thứ tự, không để lại ảnh tạm.
- Kiểm thử cập nhật: 16 mục, gồm phiên đăng nhập còn sau khi tự cập nhật, khởi động lại.
- QLVB thật, ngày 19/12/2026 (bản 1.8.0, chỉ in số lượng): đọc được mục Văn bản đến trả lại (trống với tài khoản Ban) và Văn bản đến đã xử lý (10 dòng); khóa nhận diện mới khớp 57/57 văn bản cũ; số ký hiệu đọc đúng dạng.
- Trích yếu tự soạn: 30/30 cho hồ sơ phường, 16/16 cho hồ sơ Ban. Các bộ này do chính người viết quy tắc soạn, nên chưa phải tỷ lệ đúng trên công văn thật.
- QLVB thật, ngày 19/12/2026: tự lấy đủ 57/57 văn bản qua 2 trang, lấy lại không trùng; bản mới tự mở thẻ riêng, tự vào menu Văn bản đến từ trang chủ, đọc 57/57 khớp số trên menu.
- Lúc thăm dò hộp chuyển, Claude có thấy tên 13 viên chức trong danh sách người nhận của tài khoản Ban (bộ lọc che tên người không hoạt động như dự định). Không thấy nội dung công văn. Lúc thử, Claude chỉ xem tên cột và số lượng, không xem nội dung công văn.
