"""Kiểm thử phần đọc nội dung văn bản lấy từ QLVB: tóm tắt, việc cần làm, hạn, chấm lại đề xuất, văn bản mật.
Dùng tệp PDF tự tạo với nội dung giả, dữ liệu tạm; không chạm QLVB."""
import json, os, shutil, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
g = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
t = tempfile.mkdtemp(prefix="tlcv_nd_")
shutil.copy(os.path.join(g, "cau_hinh", "don_vi_phuong.json"), os.path.join(t, "dv.json"))
os.environ.update(TLCV_DU_LIEU=t, TLCV_CAU_HINH=os.path.join(t, "dv.json"), TLCV_THIET_LAP=os.path.join(t, "tl.json"))
sys.path.insert(0, g)
import pymupdf as fitz
import may_chu as m
import xu_ly

loi = 0


def kt(ten, dk):
    global loi
    loi += not dk
    print("ĐẠT " if dk else "HỎNG", ten)


PHONG = r"C:\Windows\Fonts\times.ttf"


def pdf(chu):
    d = fitz.open()
    p = d.new_page()
    p.insert_textbox(fitz.Rect(50, 50, 545, 800), chu, fontsize=11, fontname="tnr", fontfile=PHONG if os.path.exists(PHONG) else None)
    b = d.tobytes()
    d.close()
    return b


THAN = """ỦY BAN NHÂN DÂN THÀNH PHỐ HỒ CHÍ MINH
SỞ XÂY DỰNG
Số: 901/SXD-TTr
Thành phố Hồ Chí Minh, ngày 10 tháng 12 năm 2026
V/v tăng cường kiểm tra trật tự xây dựng dịp cuối năm
Kính gửi: Ủy ban nhân dân các phường, xã.
Thực hiện Công văn số 45/UBND-ĐT ngày 01/12/2026 của Ủy ban nhân dân Thành phố, Sở Xây dựng đề nghị Ủy ban nhân dân các phường, xã tổ chức kiểm tra trật tự xây dựng các công trình trên địa bàn.
Ủy ban nhân dân các phường, xã báo cáo kết quả kiểm tra về Sở Xây dựng trước ngày 25/12/2026.
Trân trọng./.
Nơi nhận:
- Như trên;
- Lưu: VT."""

try:
    m.khoi_tao()
    m.nhan_bang([dict(so_ky_hieu="901/SXD-TTr", trich_yeu="Về việc tăng cường kiểm tra dịp cuối năm", co_quan="Sở Xây dựng", ngay="10/12/2026"),
                 dict(so_ky_hieu="902/ABC", trich_yeu="Về việc gửi tài liệu", co_quan="Cơ quan thử", ngay="11/12/2026"),
                 dict(so_ky_hieu="903/ABC", trich_yeu="Về việc thông báo nội bộ", co_quan="Cơ quan thử", ngay="12/12/2026")], "qlvb")
    m.nhan_bang([dict(so_ky_hieu="904/ABC", trich_yeu="Về việc dán tay", co_quan="Cơ quan thử", ngay="12/12/2026")], "bang")
    can = m.can_doc_noi_dung()
    kt("chỉ văn bản lấy từ QLVB, chưa có nội dung, mới được đưa vào hàng đọc", len(can) == 3)
    theo = {}
    c = m.csdl()
    for r in c.execute("SELECT id, tt FROM cv").fetchall():
        theo[json.loads(r["tt"])["so"]] = r["id"]
    c.close()
    ds = lambda: {x["so"]: x for x in (m.dong_ra(r) for r in m.csdl().execute("SELECT * FROM cv").fetchall())}

    m.bo_sung_noi_dung(theo["901"], pdf(THAN))
    x = ds()["901"]
    kt("đọc xong: có tóm tắt nội dung", x.get("noi_dung") == "da_doc" and "đề nghị" in x.get("tom_tat", ""))
    kt("tóm tắt bỏ phần dẫn 'Thực hiện Công văn...'", not x["tom_tat"].startswith("Thực hiện"))
    kt("có việc cần làm trích từ nội dung", any("báo cáo kết quả" in v for v in x["viec"]))
    kt("danh sách không có hạn: lấy hạn trong nội dung", x["han"] == "2026-12-25")
    kt("giữ tệp để mở Bản gốc", x["co_tep"])
    kt("đề xuất được chấm lại theo nội dung", x["dx"]["chu_tri"] == "KTHTDT")
    kt("không còn cảnh báo 'Chỉ có trích yếu'", not any(c_.startswith("Chỉ có trích yếu") for c_ in x["canh_bao"]))
    kt("văn bản đã đọc ra khỏi hàng đọc", theo["901"] not in [i for i, _ in m.can_doc_noi_dung()])

    m.bo_sung_noi_dung(theo["902"], None, "khong_tep")
    x = ds()["902"]
    kt("không có tệp: ghi lý do, sẽ thử lại", x["lan_doc"] == 1 and any("không có tệp" in c_ for c_ in x["canh_bao"]) and theo["902"] in [i for i, _ in m.can_doc_noi_dung()])
    m.bo_sung_noi_dung(theo["902"], None, "khong_tep"); m.bo_sung_noi_dung(theo["902"], None, "khong_tep")
    kt("thử 3 lần không được thì thôi", theo["902"] not in [i for i, _ in m.can_doc_noi_dung()])

    m.bo_sung_noi_dung(theo["903"], pdf("MẬT\n" + THAN))
    x = ds()["903"]
    c = m.csdl(); r = c.execute("SELECT than, tep FROM cv WHERE id=?", (theo["903"],)).fetchone(); c.close()
    kt("văn bản có dấu mật: không giữ nội dung, không giữ tệp", x["noi_dung"] == "mat" and r["than"] == "" and not r["tep"] and not x.get("tom_tat"))
    kt("thư mục tệp không còn bản sao văn bản mật", len(os.listdir(m.thu_muc_tep())) == 1)

    # bản scan dài: nhận chữ quá 6 trang (trước 1.8.0 dừng ở trang 6), giữ đúng thứ tự trang
    if xu_ly.co_ocr():
        import time
        from PIL import Image, ImageDraw, ImageFont
        ft = ImageFont.truetype(r"C:\Windows\Fonts\times.ttf", 40)
        scan = fitz.open()
        TU = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india"]
        for i in range(1, 10):
            im = Image.new("L", (1240, 600), 255)
            ImageDraw.Draw(im).text((80, 120), f"Trang {TU[i - 1]}: noi dung kiem tra nhan dang chu", font=ft, fill=0)
            pth = os.path.join(t, f"s{i}.png"); im.save(pth)
            pg = scan.new_page(width=595, height=288); pg.insert_image(pg.rect, filename=pth)
        scan.save(os.path.join(t, "scan9.pdf"))
        t0 = time.time(); d = xu_ly.doc_tep(os.path.join(t, "scan9.pdf")); giay = time.time() - t0
        vi_tri = [d["chu"].lower().find(w) for w in TU]
        kt(f"bản scan 9 trang: đọc đủ 9 trang, đúng thứ tự ({giay:.0f} giây)", d["scan"] and d["da_doc"] == 9 and all(v >= 0 for v in vi_tri) and vi_tri == sorted(vi_tri))
        kt("bản scan: không để lại ảnh tạm", not [f for f in os.listdir(t) if f.startswith("tmp")])
        kt("dùng Tesseract đi kèm khi có", xu_ly._tesseract() == (xu_ly.TESS_KEM if os.path.exists(xu_ly.TESS_KEM) else xu_ly._tesseract()))
    else:
        kt("máy kiểm thử có Tesseract để thử bản scan dài", False)

    kt("tóm tắt rỗng khi chỉ có câu căn cứ", xu_ly.tom_tat(["Căn cứ Luật Tổ chức chính quyền địa phương năm 2025 và các văn bản hướng dẫn."]) == "")
finally:
    shutil.rmtree(t, ignore_errors=True)
print("Số mục hỏng:", loi)
sys.exit(bool(loi))
