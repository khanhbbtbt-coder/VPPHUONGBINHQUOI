"""Máy chủ nội bộ của Trợ lý công văn. Chỉ nghe ở 127.0.0.1, không gọi ra mạng."""
import hashlib
import re
import io
import json
import os
import secrets
import sqlite3
import sys
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
import webbrowser
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

import cap_nhat
import dang_nhap
import ket_noi_qlvb
import xu_ly
from phien_ban import PHIEN_BAN

GOC = os.path.dirname(os.path.abspath(__file__))
# Kiểm thử: TLCV_DU_LIEU + TLCV_CAU_HINH cố định một hồ sơ, không mở Chrome, không tự lấy.
DU_LIEU_CO_DINH = os.environ.get("TLCV_DU_LIEU")
CAU_HINH_CO_DINH = os.environ.get("TLCV_CAU_HINH")
KIEM_THU = bool(DU_LIEU_CO_DINH or os.environ.get("TLCV_KHONG_CHROME"))
CONG = int(os.environ.get("TLCV_CONG", "8777"))
TRANG_CONG_CU = f"http://127.0.0.1:{CONG}/"
TRANG_QLVB = "https://qlvb.tphcm.gov.vn/qlvbdh/main"
CONG_CHROME = 9222
HO_SO = {"phuong": "UBND phường Bình Quới", "ban": "Ban QLDA đầu tư xây dựng phường Bình Quới"}


def _goc_nguoi_dung():
    """Bản cài đặt (có tệp ban_cai_dat.txt): dữ liệu ở %LOCALAPPDATA%\\TroLyPhanCongVan, tách khỏi chương trình
    để cập nhật không đụng tới. Bản chạy từ mã nguồn: dữ liệu ngay trong thư mục mã nguồn."""
    if os.environ.get("TLCV_GOC_DU_LIEU"):
        return os.environ["TLCV_GOC_DU_LIEU"]
    if os.path.exists(os.path.join(GOC, "ban_cai_dat.txt")):
        return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "TroLyPhanCongVan")
    return GOC


DU_LIEU_GOC = os.path.join(_goc_nguoi_dung(), "du_lieu")
CAU_HINH_ND = os.path.join(DU_LIEU_GOC, "cau_hinh")  # cấu hình bạn đã sửa; bản cập nhật chỉ thay cau_hinh/ mặc định
THIET_LAP = os.environ.get("TLCV_THIET_LAP") or os.path.join(CAU_HINH_ND, "thiet_lap.json")


def chuan_bi_cau_hinh():
    """Lần đầu chạy: chép cấu hình mặc định sang thư mục cấu hình của bạn. Đã có thì giữ nguyên."""
    if CAU_HINH_CO_DINH:
        return
    os.makedirs(CAU_HINH_ND, exist_ok=True)
    for ten in ("don_vi_phuong.json", "don_vi_ban.json", "thiet_lap.json"):
        dich, nguon = os.path.join(CAU_HINH_ND, ten), os.path.join(GOC, "cau_hinh", ten)
        if not os.path.exists(dich) and os.path.exists(nguon):
            shutil.copy2(nguon, dich)


def thiet_lap():
    try:
        with open(THIET_LAP, encoding="utf-8") as f:
            t = json.load(f)
    except (OSError, ValueError):
        t = {}
    return dict(ho_so=t.get("ho_so") if t.get("ho_so") in HO_SO else "phuong", chu_ky_phut=max(3, int(t.get("chu_ky_phut") or 10)),
                tu_kiem_tra_cap_nhat=t.get("tu_kiem_tra_cap_nhat", True) is not False, tu_chuyen=t.get("tu_chuyen") is True)


def ho_so():
    return thiet_lap()["ho_so"]


def thu_muc():
    return DU_LIEU_CO_DINH or os.path.join(DU_LIEU_GOC, ho_so())


def thu_muc_tep():
    return os.path.join(thu_muc(), "tep")


def cau_hinh():
    return CAU_HINH_CO_DINH or os.path.join(CAU_HINH_ND, f"don_vi_{ho_so()}.json")
KHOA = secrets.token_urlsafe(24)
TK = dang_nhap.TaiKhoan(os.environ.get("TLCV_TAI_KHOAN") or os.path.join(CAU_HINH_ND, "tai_khoan.json"),
                        os.path.join(DU_LIEU_CO_DINH or DU_LIEU_GOC, "phien.json"))
TEN_COOKIE = "tlcv_phien"
TAC_GIA = "Phát triển bởi Lê Duy Khánh – Phòng HCTH BQLDA.PBQ"
TOI_DA = 60 * 1024 * 1024
DUOI = {".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".tif": "image/tiff", ".tiff": "image/tiff"}
khoa_ghi = threading.Lock()


class Loi(Exception):
    pass


def csdl():
    c = sqlite3.connect(os.path.join(thu_muc(), "cong_van.db"), timeout=20)
    c.row_factory = sqlite3.Row
    return c


def khoi_tao():
    os.makedirs(thu_muc_tep(), exist_ok=True)
    c = csdl()
    c.execute("CREATE TABLE IF NOT EXISTS cv(id INTEGER PRIMARY KEY, bam TEXT UNIQUE, trang_thai TEXT NOT NULL,"
              " tt TEXT NOT NULL, than TEXT NOT NULL, dx TEXT NOT NULL, qd TEXT, tep TEXT, tao_luc TEXT)")
    c.commit()
    c.close()


def don_vi():
    with open(cau_hinh(), encoding="utf-8") as f:
        return json.load(f)["don_vi"]


def chuyen_du_lieu_cu():
    """Bản trước lưu thẳng ở du_lieu/. Chuyển sang hồ sơ UBND phường, hồ sơ chính của công cụ."""
    cu, moi = DU_LIEU_GOC, os.path.join(DU_LIEU_GOC, "phuong")
    if os.path.exists(os.path.join(cu, "cong_van.db")) and not os.path.exists(os.path.join(moi, "cong_van.db")):
        os.makedirs(moi, exist_ok=True)
        for ten in ("cong_van.db", "tep"):
            if os.path.exists(os.path.join(cu, ten)):
                shutil.move(os.path.join(cu, ten), os.path.join(moi, ten))
        return True
    return False


LOGO_RIENG = os.path.join(CAU_HINH_ND, "logo_rieng.b64")  # logo bạn chọn trong mục Đơn vị và cài đặt; cập nhật không đụng tới


def logo_uri():
    """Trả về (địa chỉ favicon, thẻ ảnh logo). Có logo riêng thì dùng logo riêng, không thì dùng cau_hinh/logo.b64."""
    rieng = os.path.exists(LOGO_RIENG) and not CAU_HINH_CO_DINH
    p = LOGO_RIENG if rieng else os.path.join(GOC, "cau_hinh", "logo.b64")
    if not os.path.exists(p):
        return "", ""
    with open(p, encoding="ascii") as f:
        uri = "data:image/png;base64," + f.read().strip()
    return uri, f'<img src="{uri}" alt="Logo đơn vị">'


def doi_logo(du_lieu_uri):
    """Nhận ảnh PNG/JPG (data URI) từ giao diện, chuẩn hóa thành PNG vuông tối đa 256 điểm ảnh, bỏ siêu dữ liệu.
    Chuỗi rỗng: quay về logo mặc định."""
    import base64
    from PIL import Image
    if not du_lieu_uri:
        if os.path.exists(LOGO_RIENG):
            os.remove(LOGO_RIENG)
        return dict(ok=True, mac_dinh=True)
    m = re.fullmatch(r"data:image/(png|jpeg|jpg|webp);base64,([A-Za-z0-9+/=]+)", du_lieu_uri)
    if not m:
        raise Loi("Chỉ nhận ảnh PNG, JPG hoặc WEBP.")
    tho = base64.b64decode(m.group(2))
    if len(tho) > 8 * 1024 * 1024:
        raise Loi("Ảnh lớn hơn 8 MB.")
    try:
        im = Image.open(io.BytesIO(tho))
        im.load()
    except Exception:
        raise Loi("Không đọc được ảnh.")
    if im.width < 32 or im.height < 32:
        raise Loi("Ảnh quá nhỏ, cần ít nhất 32 × 32 điểm ảnh.")
    im = im.convert("RGBA")
    canh = max(im.size)
    vuong = Image.new("RGBA", (canh, canh), (255, 255, 255, 0))
    vuong.paste(im, ((canh - im.width) // 2, (canh - im.height) // 2))
    vuong.thumbnail((256, 256), Image.LANCZOS)
    b = io.BytesIO()
    vuong.save(b, "PNG", optimize=True)
    os.makedirs(CAU_HINH_ND, exist_ok=True)
    with open(LOGO_RIENG, "w", encoding="ascii") as f:
        f.write(base64.b64encode(b.getvalue()).decode())
    return dict(ok=True, mac_dinh=False)


def nen_dang_nhap():
    p = os.path.join(GOC, "cau_hinh", "nen_dang_nhap.b64")
    if not os.path.exists(p):
        return ""
    with open(p, encoding="ascii") as f:
        return "data:image/jpeg;base64," + f.read().strip()


def lich_su(c):
    """Quyết định Chánh Văn phòng đã duyệt, dùng làm tiền lệ."""
    r = c.execute("SELECT tt, qd FROM cv WHERE qd IS NOT NULL ORDER BY id DESC LIMIT 3000").fetchall()
    return [dict(trich_yeu=json.loads(x["tt"])["trich_yeu"], co_quan=json.loads(x["tt"]).get("co_quan", ""),
                 chu_tri=json.loads(x["qd"])["chu_tri"]) for x in r]


def tinh_dx(tt, than, dv, ls):
    return xu_ly.de_xuat(tt["trich_yeu"], than, tt["ky_hieu"], dv, ls, tt["don_thu"], tt.get("co_quan", ""),
                         " ".join([tt.get("tom_tat", "")] + list(tt.get("viec", []))) if than else "")


def dong_ra(r):
    d = dict(id=r["id"], trang_thai=r["trang_thai"], dx=json.loads(r["dx"]), qd=json.loads(r["qd"]) if r["qd"] else None,
             co_tep=bool(r["tep"]), tao_luc=r["tao_luc"])
    d.update(json.loads(r["tt"]))
    return d


def them(tt, than, bam, tep=None):
    with khoa_ghi:
        c = csdl()
        try:
            cu = c.execute("SELECT id FROM cv WHERE bam=?", (bam,)).fetchone()
            if cu:
                return dict(trung=True, id=cu["id"])
            dx = tinh_dx(tt, than, don_vi(), lich_su(c))
            i = c.execute("INSERT INTO cv(bam,trang_thai,tt,than,dx,tep,tao_luc) VALUES(?,?,?,?,?,?,?)",
                          (bam, "cho", json.dumps(tt, ensure_ascii=False), than, json.dumps(dx, ensure_ascii=False), tep,
                           datetime.now().isoformat(timespec="seconds"))).lastrowid
            c.commit()
            return dict(id=i)
        finally:
            c.close()


def nhan_tep(ten, du_lieu):
    ten = os.path.basename(ten.replace("\\", "/"))[:200] or "khong-ten"
    duoi = os.path.splitext(ten)[1].lower()
    if duoi not in DUOI:
        raise Loi("Chỉ đọc được PDF, DOCX và ảnh. Tệp .doc cần lưu lại thành .docx.")
    bam = hashlib.sha256(du_lieu).hexdigest()
    c = csdl()
    cu = c.execute("SELECT id FROM cv WHERE bam=?", (bam,)).fetchone()
    c.close()
    if cu:
        return dict(trung=True, id=cu["id"])
    luu = os.path.join(thu_muc_tep(), bam[:32] + duoi)
    with open(luu, "wb") as f:
        f.write(du_lieu)
    giu = False
    try:
        try:
            d = xu_ly.doc_tep(luu)
        except ValueError as e:
            raise Loi(str(e))
        except Exception:
            raise Loi("Không mở được tệp, có thể tệp hỏng.")
        if xu_ly.kiem_tra_mat(d["chu"]):
            return dict(mat=True)  # không lưu nội dung, tệp sao bị xóa ở finally
        tt = xu_ly.phan_tich(d["chu"], d["scan"])
        if d["so_trang"] and d["da_doc"] < d["so_trang"]:
            tt["canh_bao"].append(f"Mới đọc {d['da_doc']}/{d['so_trang']} trang, hạn ở trang sau có thể bị sót.")
        tt.update(nguon="tep", ten_tep=ten, so_trang=d["so_trang"], don_thu=xu_ly.la_don_thu(tt["trich_yeu"], d["chu"]))
        kq = them(tt, d["chu"], bam, os.path.basename(luu))
        giu = "trung" not in kq
        return kq
    finally:
        if not giu:
            os.unlink(luu)


LY_DO_DOC = dict(khong_tep="Văn bản không có tệp đính kèm xem được trên QLVB.", khong_tai="QLVB chưa tải được tệp của văn bản.",
                 qua_lon="Tệp quá lớn (trên 40 MB), chưa đọc.", khong_xem="QLVB không mở khung xem tệp.", khong_mo="Không mở được chi tiết văn bản trên QLVB.",
                 loi="Không mở được tệp, có thể tệp hỏng.")


def can_doc_noi_dung(toi_da=15):
    """Văn bản lấy từ QLVB, còn chờ duyệt hoặc chờ chuyển, chưa có nội dung (thử tối đa 3 lần). Chờ duyệt và mới nhất trước."""
    c = csdl()
    try:
        r = c.execute("SELECT id, bam, tt FROM cv WHERE trang_thai IN ('cho','duyet') AND than='' "
                      "ORDER BY trang_thai='cho' DESC, id DESC").fetchall()
    finally:
        c.close()
    ra = []
    for x in r:
        tt = json.loads(x["tt"])
        if tt.get("nguon") == "qlvb" and tt.get("noi_dung") not in ("da_doc", "mat", "khong_chu") and tt.get("lan_doc", 0) < 3:
            ra.append((x["id"], x["bam"]))
    return ra[:toi_da]


def bo_sung_noi_dung(i, du_lieu, ly_do=""):
    """Gắn nội dung đọc từ tệp PDF của văn bản (lấy trên QLVB) vào văn bản đã có: tóm tắt, việc cần làm, hạn, chấm lại đề xuất.
    Tệp và nội dung chỉ lưu trên máy này. Văn bản có dấu mật: không giữ tệp, không giữ nội dung."""
    with khoa_ghi:
        c = csdl()
        try:
            r = c.execute("SELECT * FROM cv WHERE id=?", (i,)).fetchone()
            if not r:
                return
            tt = json.loads(r["tt"])
            tt["lan_doc"] = tt.get("lan_doc", 0) + 1
            tt["canh_bao"] = [x for x in tt.get("canh_bao", []) if not x.startswith(("Chỉ có trích yếu", "Chưa đọc được nội dung"))]
            than, tep, dx = "", r["tep"], r["dx"]
            if du_lieu is None:
                tt["noi_dung"] = ly_do or "khong_tep"
                tt["canh_bao"].append("Chưa đọc được nội dung: " + LY_DO_DOC.get(tt["noi_dung"], "lỗi không rõ.") + (" Công cụ sẽ thử lại." if tt["lan_doc"] < 3 else ""))
            else:
                luu = os.path.join(thu_muc_tep(), r["bam"][:32] + ".pdf")
                with open(luu, "wb") as f:
                    f.write(du_lieu)
                giu = False
                try:
                    d = xu_ly.doc_tep(luu)
                    if xu_ly.kiem_tra_mat(d["chu"]):
                        tt["noi_dung"] = "mat"
                        tt["canh_bao"].append("Văn bản có dấu mật: công cụ không lưu tệp và nội dung. Xử lý theo quy định bảo vệ bí mật nhà nước.")
                    elif len(xu_ly.gon(d["chu"])) < 40:
                        tt["noi_dung"], giu, tep = "khong_chu", True, os.path.basename(luu)
                        tt["canh_bao"].append("Bản scan nhưng máy chưa đọc được chữ (cần cài Tesseract OCR có gói tiếng Việt). Bấm Bản gốc để xem.")
                    else:
                        p = xu_ly.phan_tich(d["chu"], d["scan"])
                        than, giu, tep = d["chu"], True, os.path.basename(luu)
                        tt.update(noi_dung="da_doc", tom_tat=p["tom_tat"], viec=p["viec"], so_trang=d["so_trang"],
                                  don_thu=xu_ly.la_don_thu(tt["trich_yeu"], d["chu"]))
                        if p["han"]:
                            if not tt.get("han"):
                                tt["han"] = p["han"]
                            elif iso_ngay(tt["han"]) != p["han"]:
                                tt["han_khac"] = sorted(set(tt.get("han_khac", []) + [p["han"]]))
                            tt["cau_han"] = p["cau_han"]
                        tt["han_khac"] = sorted(set(tt.get("han_khac", []) + p["han_khac"]))[:5]
                        if not tt.get("khan") and p["khan"]:
                            tt["khan"] = p["khan"].upper()
                        if d["scan"]:
                            tt["canh_bao"].append("Nội dung đọc từ bản scan, chữ có thể nhận sai. Xem bản gốc khi cần.")
                        if d["so_trang"] and d["da_doc"] < d["so_trang"]:
                            tt["canh_bao"].append(f"Mới đọc {d['da_doc']}/{d['so_trang']} trang.")
                        if r["trang_thai"] == "cho":
                            dx = json.dumps(tinh_dx(tt, than, don_vi(), lich_su(c)), ensure_ascii=False)
                except Exception:
                    tt["noi_dung"] = "loi"
                    tt["canh_bao"].append("Chưa đọc được nội dung: " + LY_DO_DOC["loi"])
                finally:
                    if not giu:
                        os.unlink(luu)
            c.execute("UPDATE cv SET tt=?, than=?, tep=?, dx=? WHERE id=?", (json.dumps(tt, ensure_ascii=False), than, tep, dx, i))
            c.commit()
        finally:
            c.close()


def iso_ngay(s):
    m = re.search(r"(\d{1,2})[/.-](\d{1,2})[/.-](20\d\d)", s or "")
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else (s or "")[:10]


def doc_noi_dung(toi_da=15, giay=300):
    """Sau mỗi lần lấy danh sách: đọc nội dung các văn bản mới từ QLVB (gọi trong luồng lấy, đang giữ khoa_keo)."""
    can = can_doc_noi_dung(toi_da)
    if not can:
        return 0
    theo = {b: i for i, b in can}
    dem = [0]

    def moi_tep(bam, du_lieu, ly_do):
        bo_sung_noi_dung(theo[bam], du_lieu, ly_do)
        dem[0] += 1
        KEO["tien_do"] = f"Đang đọc nội dung văn bản {dem[0]}/{len(can)}…"
    KEO["tien_do"] = f"Đang đọc nội dung văn bản 0/{len(can)}…"
    try:
        ket_noi_qlvb.lay_noi_dung(set(theo), lambda d: bam_dong(chuan_dong(d)), moi_tep, giay=giay)
    finally:
        KEO["tien_do"] = ""
    return dem[0]


def chuan_dong(d):
    g = {k: xu_ly.gon(str(d.get(k) or ""))[:1500] for k in ("so_ky_hieu", "so_den", "trich_yeu", "co_quan", "ngay", "han", "do_mat", "do_khan")}
    if "_so_cu" in d:
        g["_so_cu"] = xu_ly.gon(str(d.get("_so_cu") or ""))[:1500]
    return g


def bam_dong(g):
    """Khóa nhận diện văn bản. Dòng tự lấy từ QLVB dùng _so_cu (cột số đầu tiên, như trước 1.8.0) để khớp văn bản đã có."""
    so = g["_so_cu"] if "_so_cu" in g else g["so_ky_hieu"]
    return hashlib.sha256("|".join([xu_ly.bo_dau(so), xu_ly.bo_dau(g["trich_yeu"]), g["ngay"]]).encode()).hexdigest()


def tach_so(so_ky_hieu):
    so, _, kh = so_ky_hieu.partition("/")
    if not kh:
        so, kh = "", so_ky_hieu
    return so.strip(), kh.strip()


def nhan_bang(cac_dong, nguon="bang"):
    """nguon='qlvb': do công cụ tự lấy từ danh sách chờ xử lý, dùng để đối chiếu trạng thái về sau."""
    kq = dict(moi=0, trung=0, mat=0, bo=0)
    for d in cac_dong[:3000]:
        g = chuan_dong(d)
        if xu_ly.bo_dau(g["do_mat"]) in ("mat", "toi mat", "tuyet mat"):
            kq["mat"] += 1
            continue
        if len(g["trich_yeu"]) < 5:
            kq["bo"] += 1
            continue
        so, kh = tach_so(g["so_ky_hieu"])
        khan = g["do_khan"] if xu_ly.bo_dau(g["do_khan"]) in ("khan", "thuong khan", "hoa toc") else ""
        tt = dict(so=so, ky_hieu=kh, so_ky_hieu=g["so_ky_hieu"], so_den=g["so_den"], ngay=g["ngay"], co_quan=g["co_quan"], trich_yeu=g["trich_yeu"], han=g["han"],
                  han_khac=[], cau_han="Hạn lấy từ danh sách QLVB" if g["han"] else "", khan=khan.upper(), viec=[],
                  canh_bao=["Chỉ có trích yếu từ danh sách. Công cụ sẽ tự đọc nội dung từ QLVB." if nguon == "qlvb" else "Chỉ có trích yếu từ danh sách. Thả thêm tệp văn bản để có việc cần làm và hạn."],
                  nguon=nguon, ten_tep="", so_trang=None, don_thu=xu_ly.la_don_thu(g["trich_yeu"], ""))
        r = them(tt, "", bam_dong(g))
        if "trung" in r and nguon == "qlvb":
            if nhan_nguon_qlvb(r["id"], g):
                kq["sua_so"] = kq.get("sua_so", 0) + 1
        kq["trung" if "trung" in r else "moi"] += 1
    return kq


def nhan_nguon_qlvb(i, g=None):
    """Văn bản đã có (dán tay hoặc lấy bằng bản cũ) nay thấy trong danh sách tự lấy: đánh dấu để đối chiếu.
    Bản trước 1.8.0 lưu nhầm số đến làm số ký hiệu: sửa lại theo cột Số ký hiệu. Trả về True nếu đã sửa số."""
    with khoa_ghi:
        c = csdl()
        try:
            r = c.execute("SELECT tt FROM cv WHERE id=?", (i,)).fetchone()
            tt = json.loads(r["tt"])
            doi = sua = False
            if tt.get("nguon") == "bang":
                tt["nguon"], doi = "qlvb", True
            if g and g.get("so_ky_hieu") and tt.get("so_ky_hieu") != g["so_ky_hieu"]:
                tt["so"], tt["ky_hieu"] = tach_so(g["so_ky_hieu"])
                tt.update(so_ky_hieu=g["so_ky_hieu"], so_den=g.get("so_den", ""))
                doi = sua = True
            if doi:
                c.execute("UPDATE cv SET tt=? WHERE id=?", (json.dumps(tt, ensure_ascii=False), i))
                c.commit()
            return sua
        finally:
            c.close()


def dong_bo(cac_dong, bat_dau=""):
    """Đối chiếu với danh sách chờ xử lý vừa đọc đủ trên QLVB (bat_dau: lúc bắt đầu đọc).
    Không còn trong danh sách: đã duyệt -> coi như đã chuyển; chưa duyệt -> xử lý ngoài công cụ; ghi lúc thấy vắng (vang_luc)
    để đối chiếu tiếp với mục Trả lại, Đã xử lý trên QLVB (doi_chieu_qlvb).
    Quay lại danh sách: 'ngoài công cụ' -> chờ duyệt; đã chuyển hoặc bị trả lại mà trước đó đã thấy vắng -> chờ duyệt lại (bị trả về)."""
    con = {bam_dong(chuan_dong(d)) for d in cac_dong}
    doi, luc = dict(xong=0, ngoai=0, lai=0, ve=0), datetime.now().isoformat(timespec="milliseconds")
    with khoa_ghi:
        c = csdl()
        try:
            for r in c.execute("SELECT id, bam, trang_thai, tt, qd FROM cv").fetchall():
                tt = json.loads(r["tt"])
                if tt.get("nguon") != "qlvb":
                    continue
                qd = json.loads(r["qd"]) if r["qd"] else None
                if r["bam"] in con:
                    if r["trang_thai"] == "ngoai":
                        tt.pop("vang_luc", None)
                        tt.pop("doi_chieu", None)
                        c.execute("UPDATE cv SET trang_thai='cho', tt=? WHERE id=?", (json.dumps(tt, ensure_ascii=False), r["id"]))
                        doi["lai"] += 1
                    elif r["trang_thai"] in ("xong", "tra_lai") and tt.get("vang_luc") and (not bat_dau or tt["vang_luc"] < bat_dau):
                        # đã rời danh sách chờ rồi nay quay lại: bị trả về để xử lý lại
                        tt.update(bi_tra_ve=luc, qd_truoc=qd)
                        tt.pop("vang_luc", None)
                        tt.pop("doi_chieu", None)
                        c.execute("UPDATE cv SET trang_thai='cho', qd=NULL, tt=? WHERE id=?", (json.dumps(tt, ensure_ascii=False), r["id"]))
                        doi["ve"] += 1
                    continue
                if r["trang_thai"] not in ("duyet", "cho", "xong", "ngoai"):
                    continue
                if not tt.get("vang_luc"):
                    tt["vang_luc"] = luc
                    if qd and (qd.get("chuyen") or {}).get("tt") == "xong":
                        tt["doi_chieu"] = dict(kq="cong_cu", luc=luc)  # công cụ đã chuyển và QLVB báo thành công
                if r["trang_thai"] == "duyet":
                    qd["tu_dong_xong"] = luc
                    c.execute("UPDATE cv SET trang_thai='xong', qd=?, tt=? WHERE id=?", (json.dumps(qd, ensure_ascii=False), json.dumps(tt, ensure_ascii=False), r["id"]))
                    doi["xong"] += 1
                elif r["trang_thai"] == "cho":
                    c.execute("UPDATE cv SET trang_thai='ngoai', tt=? WHERE id=?", (json.dumps(tt, ensure_ascii=False), r["id"]))
                    doi["ngoai"] += 1
                else:
                    c.execute("UPDATE cv SET tt=? WHERE id=?", (json.dumps(tt, ensure_ascii=False), r["id"]))
            c.commit()
        finally:
            c.close()
    return doi


DOI_CHIEU_LAN = 3  # thử đối chiếu tối đa 3 lần lấy (khoảng 30 phút) rồi để "chưa xác định"


def can_doi_chieu():
    """Văn bản đã rời danh sách chờ trong 30 ngày qua mà chưa rõ đi đâu."""
    ra = []
    han = (datetime.now().timestamp() - 30 * 86400)
    c = csdl()
    try:
        for r in c.execute("SELECT id, trang_thai, tt FROM cv WHERE trang_thai IN ('xong','ngoai')").fetchall():
            tt = json.loads(r["tt"])
            dc = tt.get("doi_chieu") or {}
            if tt.get("nguon") != "qlvb" or not tt.get("vang_luc") or dc.get("kq") in ("cong_cu", "da_xu_ly", "tra_lai"):
                continue
            if dc.get("lan", 0) >= DOI_CHIEU_LAN or datetime.fromisoformat(tt["vang_luc"]).timestamp() < han:
                continue
            ra.append((r["id"], tt))
    finally:
        c.close()
    return ra


def doi_chieu_qlvb():
    """Văn bản rời danh sách chờ đã đi đâu: tìm trong mục 'Văn bản đến trả lại' và 'Văn bản đến đã xử lý' của QLVB.
    Có trong Trả lại -> trạng thái tra_lai (bị trả lại hoặc thu hồi). Có trong Đã xử lý -> xác nhận đã xử lý trên QLVB.
    Không thấy ở đâu -> thử lại ở lần lấy sau; quá 3 lần -> 'chưa xác định' (có thể bị thu hồi, hoặc nằm ngoài các trang đã đọc).
    Trả về dict đếm, hoặc None nếu không có gì cần đối chiếu."""
    cac = can_doi_chieu()
    if not cac:
        return None
    ds = {}
    for ma in ("tra_lai", "da_xu_ly"):
        ds[ma] = ket_noi_qlvb.doc_muc(ma, 6)[0]
    dem, luc = dict(tra_lai=0, da_xu_ly=0, chua_ro=0), datetime.now().isoformat(timespec="seconds")
    with khoa_ghi:
        c = csdl()
        try:
            for i, tt in cac:
                ty = tt.get("trich_yeu", "")
                so = tt.get("so_ky_hieu", "")
                dc = dict(tt.get("doi_chieu") or {})
                if ket_noi_qlvb.khop_doi_chieu(so, ty, ds["tra_lai"]):
                    tt["doi_chieu"] = dict(kq="tra_lai", luc=luc)
                    c.execute("UPDATE cv SET trang_thai='tra_lai', tt=? WHERE id=?", (json.dumps(tt, ensure_ascii=False), i))
                    dem["tra_lai"] += 1
                    continue
                if ket_noi_qlvb.khop_doi_chieu(so, ty, ds["da_xu_ly"]):
                    tt["doi_chieu"] = dict(kq="da_xu_ly", luc=luc)
                    dem["da_xu_ly"] += 1
                else:
                    lan = dc.get("lan", 0) + 1
                    tt["doi_chieu"] = dict(kq="khong_thay" if lan >= DOI_CHIEU_LAN else "dang_tim", luc=luc, lan=lan)
                    dem["chua_ro"] += lan >= DOI_CHIEU_LAN
                c.execute("UPDATE cv SET tt=? WHERE id=?", (json.dumps(tt, ensure_ascii=False), i))
            c.commit()
        finally:
            c.close()
    return dem


def duyet(ds):
    ma = {d["ma"] for d in don_vi()}
    with khoa_ghi:
        c = csdl()
        try:
            for x in ds:
                if x["chu_tri"] not in ma:
                    raise Loi("Chưa chọn đơn vị chủ trì.")
                qd = dict(chu_tri=x["chu_tri"], phoi_hop=[p for p in x.get("phoi_hop", []) if p in ma and p != x["chu_tri"]],
                          han=str(x.get("han") or "")[:10], y_kien=str(x.get("y_kien") or "")[:2000],
                          luc=datetime.now().isoformat(timespec="seconds"))
                c.execute("UPDATE cv SET qd=?, trang_thai='duyet' WHERE id=?", (json.dumps(qd, ensure_ascii=False), int(x["id"])))
            c.commit()
        finally:
            c.close()


CHUYEN = dict(dang=None, lan=0, loai="", thong_diep="", id=None)
HANG_CHUYEN = []
khoa_hang = threading.Condition()


def _sua_qd(i, **them):
    with khoa_ghi:
        c = csdl()
        try:
            r = c.execute("SELECT qd FROM cv WHERE id=?", (i,)).fetchone()
            if r and r["qd"]:
                qd = json.loads(r["qd"])
                qd.update(them)
                c.execute("UPDATE cv SET qd=? WHERE id=?", (json.dumps(qd, ensure_ascii=False), i))
                c.commit()
        finally:
            c.close()


def xep_chuyen(ids):
    """Đưa văn bản đã duyệt, lấy từ QLVB, vào hàng chờ chuyển trên QLVB (chuyển lần lượt từng văn bản ở luồng nền)."""
    so = 0
    c = csdl()
    try:
        cac = [c.execute("SELECT id, tt, trang_thai FROM cv WHERE id=?", (int(i),)).fetchone() for i in ids]
    finally:
        c.close()
    for r in cac:
        if not r or r["trang_thai"] != "duyet" or json.loads(r["tt"]).get("nguon") != "qlvb":
            continue
        with khoa_hang:
            if r["id"] in HANG_CHUYEN or CHUYEN["dang"] == r["id"]:
                continue
            _sua_qd(r["id"], chuyen=dict(tt="cho", luc=datetime.now().isoformat(timespec="seconds"), tb="Đang chờ chuyển trên QLVB."))
            HANG_CHUYEN.append(r["id"])
            khoa_hang.notify()
            so += 1
    return so


def chuyen_mot(i):
    """Chuyển một văn bản đã duyệt trên QLVB: mở hộp chuyển ở thẻ Điền sẵn, chọn người nhận, ghi ý kiến, kiểm tra khớp rồi bấm Chuyển.
    Không khớp hoặc QLVB không nhận: dừng, để nguyên hộp đã điền cho người dùng xem."""
    c = csdl()
    try:
        r = c.execute("SELECT * FROM cv WHERE id=?", (i,)).fetchone()
    finally:
        c.close()
    if not r or r["trang_thai"] != "duyet" or not r["qd"]:
        return
    qd = json.loads(r["qd"])
    dv = {d["ma"]: d for d in don_vi()}
    gan = {m: dv[m].get("nhan_qlvb", "") for m in [qd["chu_tri"], *qd["phoi_hop"]] if m in dv}
    thieu = [dv[m]["ngan"] for m, v in gan.items() if not v]
    luc = datetime.now().isoformat(timespec="seconds")
    if thieu:
        _sua_qd(i, chuyen=dict(tt="loi", luc=luc, tb="Chưa chuyển: chưa gắn người nhận QLVB cho " + ", ".join(thieu)
                               + ". Gắn ở mục Đơn vị và cài đặt, hoặc bấm Điền sẵn trên QLVB để chuyển tay."))
        CHUYEN.update(loai="thieu_nguoi_nhan", thong_diep="Chưa gắn người nhận QLVB cho " + ", ".join(thieu) + ".")
        return
    _sua_qd(i, chuyen=dict(tt="dang", luc=luc, tb="Đang chuyển trên QLVB…"))
    gia = os.environ.get("TLCV_GIA_CHUYEN")  # kiểm thử: không chạm QLVB, giả kết quả
    with khoa_dien:
        if gia:
            time.sleep(0.3)
            kq = dict(gui=dict(ok=gia == "ok", ly_do="QLVB báo: Thực hiện thành công." if gia == "ok" else "QLVB không nhận: thử nghiệm."), nguoi_nhan=[])
        elif KIEM_THU:
            kq = dict(gui=dict(ok=False, ly_do="Không chuyển trên QLVB khi đang kiểm thử."), nguoi_nhan=[])
        else:
            kq = ket_noi_qlvb.dien_san(r["bam"], lambda d: bam_dong(chuan_dong(d)), chu_tri=gan[qd["chu_tri"]],
                                       phoi_hop=[gan[m] for m in qd["phoi_hop"]], y_kien=qd.get("y_kien", ""), gui=True)
    if kq.get("nguoi_nhan"):
        with open(os.path.join(thu_muc(), "nguoi_nhan_qlvb.json"), "w", encoding="utf-8") as f:
            json.dump(kq["nguoi_nhan"], f, ensure_ascii=False, indent=1)
    g = kq.get("gui") or dict(ok=False, ly_do="Không rõ kết quả.")
    luc = datetime.now().isoformat(timespec="seconds")
    if g["ok"]:
        _sua_qd(i, chuyen=dict(tt="xong", luc=luc, tb=g["ly_do"]), tu_dong_chuyen=luc)
        doi_trang_thai([i], "xong")
        CHUYEN.update(loai="ok", thong_diep="Đã chuyển trên QLVB.")
    else:
        _sua_qd(i, chuyen=dict(tt="loi", luc=luc, tb="Chưa chuyển: " + g["ly_do"] + " Hộp chuyển đã điền sẵn ở thẻ Điền sẵn trong cửa sổ Chrome của công cụ; xem lại rồi tự bấm Chuyển."))
        CHUYEN.update(loai="loi", thong_diep="Chưa chuyển được: " + g["ly_do"])


def vong_chuyen():
    while True:
        with khoa_hang:
            while not HANG_CHUYEN:
                khoa_hang.wait()
            i = HANG_CHUYEN.pop(0)
            CHUYEN.update(dang=i, id=i)
        try:
            chuyen_mot(i)
        except ket_noi_qlvb.LoiKetNoi as e:
            _sua_qd(i, chuyen=dict(tt="loi", luc=datetime.now().isoformat(timespec="seconds"), tb="Chưa chuyển: " + str(e)))
            CHUYEN.update(loai=e.ma, thong_diep=str(e))
        except Exception as e:
            ghi_loi_he_thong(type(e), e, e.__traceback__)
            _sua_qd(i, chuyen=dict(tt="loi", luc=datetime.now().isoformat(timespec="seconds"), tb="Chưa chuyển: lỗi trong công cụ, chi tiết ở loi.txt."))
            CHUYEN.update(loai="loi", thong_diep="Lỗi khi chuyển trên QLVB.")
        finally:
            CHUYEN.update(dang=None, lan=CHUYEN["lan"] + 1)
            ghi_nhat_ky(f"chuyen | {CHUYEN['loai']}")


def doi_trang_thai(ids, tt):
    with khoa_ghi:
        c = csdl()
        try:
            for i in ids:
                if tt == "xoa":
                    r = c.execute("SELECT tep FROM cv WHERE id=?", (int(i),)).fetchone()
                    if r and r["tep"] and os.path.exists(os.path.join(thu_muc_tep(), r["tep"])):
                        os.unlink(os.path.join(thu_muc_tep(), r["tep"]))
                    c.execute("DELETE FROM cv WHERE id=?", (int(i),))
                elif tt == "cho":
                    c.execute("UPDATE cv SET trang_thai='cho', qd=NULL WHERE id=?", (int(i),))
                elif tt == "xong":
                    c.execute("UPDATE cv SET trang_thai='xong' WHERE id=? AND qd IS NOT NULL", (int(i),))
                elif tt == "duyet":
                    c.execute("UPDATE cv SET trang_thai='duyet' WHERE id=? AND qd IS NOT NULL", (int(i),))
                else:
                    raise Loi("Trạng thái không hợp lệ.")
            c.commit()
        finally:
            c.close()


def tinh_lai():
    with khoa_ghi:
        c = csdl()
        try:
            dv, ls = don_vi(), lich_su(c)
            for r in c.execute("SELECT id, tt, than FROM cv WHERE trang_thai='cho'").fetchall():
                c.execute("UPDATE cv SET dx=? WHERE id=?", (json.dumps(tinh_dx(json.loads(r["tt"]), r["than"], dv, ls), ensure_ascii=False), r["id"]))
            c.commit()
        finally:
            c.close()


def luu_don_vi(moi):
    """Chỉ cho sửa từ khóa và cờ xác nhận; mã, tên và căn cứ giữ nguyên."""
    with khoa_ghi:
        cu = don_vi()
        theo = {d["ma"]: d for d in moi}
        for d in cu:
            m = theo.get(d["ma"])
            if not m:
                continue
            d["da_xac_nhan"] = bool(m["da_xac_nhan"])
            if "nhan_qlvb" in m:
                d["nhan_qlvb"] = str(m["nhan_qlvb"] or "")[:100]
            for lv, lm in zip(d["linh_vuc"], m["linh_vuc"]):
                lv["tu_khoa"] = list(dict.fromkeys(xu_ly.gon(str(t)).lower() for t in lm["tu_khoa"] if xu_ly.bo_dau(str(t))))[:200]
        with open(cau_hinh(), encoding="utf-8") as f:
            toan_bo = json.load(f)
        toan_bo["don_vi"] = cu
        tam = cau_hinh() + ".tam"
        with open(tam, "w", encoding="utf-8") as f:
            json.dump(toan_bo, f, ensure_ascii=False, indent=2)
        os.replace(tam, cau_hinh())
    tinh_lai()


KEO = dict(dang_chay=False, lan=0, luc="", loai="", thong_diep="Chưa lấy lần nào.", moi=0, doi=False, tien_do="")
khoa_keo = threading.Lock()


def keo_ngay():
    """Lấy danh sách văn bản đến từ QLVB ở luồng nền. Trả về False nếu đang lấy dở."""
    if KIEM_THU and not os.environ.get("TLCV_HTML_GIA"):
        KEO.update(loai="loi", thong_diep="Không lấy từ QLVB khi đang kiểm thử.")
        return False
    if not khoa_keo.acquire(blocking=False):
        return False
    KEO["dang_chay"] = True

    def chay():
        try:
            bat_dau = datetime.now().isoformat(timespec="milliseconds")
            dong, tt = ket_noi_qlvb.lay_danh_sach()
            kq = nhan_bang(dong, "qlvb")
            if kq.get("sua_so"):
                tinh_lai()  # số ký hiệu đúng thì quy tắc theo nơi ban hành mới chấm được
            du = tt.get("tong") is not None and tt["tong"] == len(dong)
            db = dong_bo(dong, bat_dau) if du else None
            tb = f"Đọc {len(dong)}" + (f"/{tt['tong']}" if tt.get("tong") is not None else "") + f" văn bản chờ xử lý, thêm {kq['moi']} mới"
            if kq["mat"]:
                tb += f", loại {kq['mat']} văn bản mật"
            if db and db["xong"]:
                tb += f"; {db['xong']} văn bản đã duyệt nay đã được chuyển trên QLVB"
            if db and db["ngoai"]:
                tb += f"; {db['ngoai']} văn bản được xử lý trên QLVB mà không qua công cụ"
            if db and db["lai"]:
                tb += f"; {db['lai']} văn bản quay lại danh sách chờ"
            if db and db["ve"]:
                tb += f"; {db['ve']} văn bản đã chuyển bị trả về, cần duyệt lại"
            if du:
                try:
                    dc = doi_chieu_qlvb()
                except ket_noi_qlvb.LoiKetNoi:
                    dc = None
                if dc and dc["tra_lai"]:
                    tb += f"; {dc['tra_lai']} văn bản bị trả lại hoặc thu hồi trên QLVB"
                if dc and dc["chua_ro"]:
                    tb += f"; {dc['chua_ro']} văn bản không thấy trong mục Đã xử lý và Trả lại (có thể bị thu hồi)"
                if dc and any(dc.values()):
                    db = dict(db, dc=1)
            if not du:
                tb += ". Chưa đối chiếu trạng thái vì số dòng đọc được khác số trên menu"
            KEO.update(loai="ok", moi=kq["moi"], doi=bool(db and any(db.values())), thong_diep=tb + ".")
            if not os.environ.get("TLCV_HTML_GIA"):
                try:
                    n = doc_noi_dung()
                except ket_noi_qlvb.LoiKetNoi:
                    n = 0
                if n:
                    KEO.update(doi=True, thong_diep=tb + f"; đọc nội dung {n} văn bản.")
        except ket_noi_qlvb.LoiKetNoi as e:
            KEO.update(loai=e.ma, moi=0, thong_diep=str(e))
        except Exception as e:
            ghi_loi_he_thong(type(e), e, e.__traceback__)
            KEO.update(loai="loi", moi=0, thong_diep="Lỗi khi lấy từ QLVB. Chi tiết ghi trong tệp loi.txt của thư mục dữ liệu.")
        finally:
            KEO.update(dang_chay=False, lan=KEO["lan"] + 1, luc=datetime.now().strftime("%H:%M ngày %d/%m"))
            ghi_nhat_ky(f"{KEO['loai']} | {KEO['thong_diep']}")
            khoa_keo.release()
    threading.Thread(target=chay, daemon=True).start()
    return True


DIEN = dict(dang_chay=False, lan=0, loai="", thong_diep="", id=None)
khoa_dien = threading.Lock()


def nguoi_nhan_qlvb():
    """Danh sách người nhận đọc từ hộp chuyển xử lý lần gần nhất (của tài khoản QLVB đang dùng)."""
    try:
        with open(os.path.join(thu_muc(), "nguoi_nhan_qlvb.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def dien_san_ngay(i):
    """Mở hộp chuyển xử lý trên QLVB, chọn sẵn người nhận theo quyết định đã duyệt. Không bao giờ bấm Chuyển."""
    c = csdl()
    try:
        r = c.execute("SELECT * FROM cv WHERE id=?", (int(i),)).fetchone()
    finally:
        c.close()
    if not r or not r["qd"] or r["trang_thai"] != "duyet":
        raise Loi("Chỉ điền sẵn được văn bản đã duyệt, chưa chuyển.")
    tt, qd = json.loads(r["tt"]), json.loads(r["qd"])
    if tt.get("nguon") != "qlvb":
        raise Loi("Văn bản này không lấy từ QLVB nên không điền sẵn được.")
    if KIEM_THU:
        raise Loi("Không điền sẵn trên QLVB khi đang kiểm thử.")  # tránh chạm QLVB thật qua Chrome đang mở
    if not khoa_dien.acquire(blocking=False):
        raise Loi("Đang điền sẵn một văn bản khác, chờ một chút.")
    dv = {d["ma"]: d for d in don_vi()}
    gan = {m: dv[m].get("nhan_qlvb", "") for m in [qd["chu_tri"], *qd["phoi_hop"]] if m in dv}
    thieu = [dv[m]["ngan"] for m, v in gan.items() if not v]
    DIEN.update(dang_chay=True, id=r["id"])

    def chay():
        try:
            kq = ket_noi_qlvb.dien_san(r["bam"], lambda d: bam_dong(chuan_dong(d)), chu_tri=gan.get(qd["chu_tri"], ""),
                                       phoi_hop=[gan[m] for m in qd["phoi_hop"] if gan.get(m)], y_kien=qd.get("y_kien", ""))
            if kq["nguoi_nhan"]:
                with open(os.path.join(thu_muc(), "nguoi_nhan_qlvb.json"), "w", encoding="utf-8") as f:
                    json.dump(kq["nguoi_nhan"], f, ensure_ascii=False, indent=1)
            ten = {x["id"]: x["nhan"] for x in kq["nguoi_nhan"]}
            dc = kq["da_chon"]
            tb = "Đã mở hộp chuyển xử lý trong cửa sổ Chrome của công cụ (thẻ Điền sẵn)"
            chon = ([f"{ten.get(x, x)} (xử lý chính)" for x in dc["chu_tri"]] + [f"{ten.get(x, x)} (phối hợp)" for x in dc["phoi_hop"]])
            tb += (": đã chọn " + "; ".join(chon)) if chon else ": chưa chọn người nhận nào"
            tb += ", đã ghi ý kiến." if dc["y_kien"] else "."
            if thieu:
                tb += " Chưa gắn người nhận QLVB cho " + ", ".join(thieu) + ": lần này chọn tay, rồi gắn ở mục Đơn vị và từ khóa."
            if kq["khong_thay"]:
                tb += " Có người nhận đã gắn nhưng không còn trong hộp chuyển, cần gắn lại."
            tb += " Xem lại rồi TỰ BẤM Chuyển trên QLVB."
            DIEN.update(loai="ok", thong_diep=tb)
        except ket_noi_qlvb.LoiKetNoi as e:
            DIEN.update(loai=e.ma, thong_diep=str(e))
        except Exception as e:
            ghi_loi_he_thong(type(e), e, e.__traceback__)
            DIEN.update(loai="loi", thong_diep="Lỗi khi điền sẵn trên QLVB. Chi tiết ghi trong tệp loi.txt của thư mục dữ liệu.")
        finally:
            DIEN.update(dang_chay=False, lan=DIEN["lan"] + 1)
            ghi_nhat_ky(f"dien_san | {DIEN['loai']}")
            khoa_dien.release()
    threading.Thread(target=chay, daemon=True).start()
    return dict(bat_dau=True)


def ghi_nhat_ky(dong):
    """Nhật ký lấy văn bản: chỉ thời điểm, kết quả và số lượng, không có nội dung công văn."""
    try:
        p = os.path.join(thu_muc(), "nhat_ky.txt")
        with open(p, "a", encoding="utf-8") as f:
            f.write(datetime.now().isoformat(timespec="seconds") + " | " + dong + "\n")
        if os.path.getsize(p) > 2_000_000:
            with open(p, encoding="utf-8") as f:
                cuoi = f.readlines()[-5000:]
            with open(p, "w", encoding="utf-8") as f:
                f.writelines(cuoi)
    except OSError:
        pass


def vong_tu_dong():
    time.sleep(5)
    while True:
        keo_ngay()
        time.sleep(thiet_lap()["chu_ky_phut"] * 60)


def doi_ho_so(ma):
    if ma not in HO_SO:
        raise Loi("Hồ sơ không hợp lệ.")
    with khoa_ghi:
        t = json.load(open(THIET_LAP, encoding="utf-8")) if os.path.exists(THIET_LAP) else {}
        t["ho_so"] = ma
        with open(THIET_LAP, "w", encoding="utf-8") as f:
            json.dump(t, f, ensure_ascii=False, indent=2)
    khoi_tao()


def cong_mo(cong):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", cong)) == 0


def mo_chrome(moi=False):
    """Mở cửa sổ Chrome riêng (QLVB + công cụ). Chrome đã mở thì đưa thẻ công cụ lên trước.
    moi=True (công cụ vừa khởi động, có thể là bản mới): thay thẻ công cụ cũ bằng thẻ mới, để không còn hiện giao diện cũ."""
    if cong_mo(CONG_CHROME):
        try:
            the = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{CONG_CHROME}/json/list", timeout=5).read())
            co = [t for t in the if t.get("type") == "page" and t.get("url", "").startswith(TRANG_CONG_CU)]
            if co and moi:
                urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{CONG_CHROME}/json/new?{TRANG_CONG_CU}", method="PUT"), timeout=5)
                for t in co:
                    urllib.request.urlopen(f"http://127.0.0.1:{CONG_CHROME}/json/close/{t['id']}", timeout=5)
            elif co:
                urllib.request.urlopen(f"http://127.0.0.1:{CONG_CHROME}/json/activate/{co[0]['id']}", timeout=5)
            else:
                urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{CONG_CHROME}/json/new?{TRANG_CONG_CU}", method="PUT"), timeout=5)
            return
        except Exception:
            pass
    for chrome in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                   r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                   os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")):
        if os.path.exists(chrome):
            subprocess.Popen([chrome, f"--remote-debugging-port={CONG_CHROME}", "--no-first-run", "--no-default-browser-check",
                              "--user-data-dir=" + os.path.join(DU_LIEU_GOC, "chrome-qlvb"), TRANG_QLVB, TRANG_CONG_CU])
            return
    print("Không thấy Chrome. Công cụ vẫn chạy, nhưng không tự lấy được từ QLVB.")
    webbrowser.open(TRANG_CONG_CU)


def _bieu_tuong():
    """Biểu tượng lối tắt dựng từ logo mặc định. Tên tệp theo mã băm của logo: đổi logo (bản cập nhật) là lối tắt đổi theo."""
    import base64
    with open(os.path.join(GOC, "cau_hinh", "logo.b64"), encoding="ascii") as f:
        du_lieu = base64.b64decode(f.read())
    icon = os.path.join(DU_LIEU_GOC, f"logo-{hashlib.sha256(du_lieu).hexdigest()[:10]}.ico")
    if not os.path.exists(icon):
        from PIL import Image
        os.makedirs(DU_LIEU_GOC, exist_ok=True)
        Image.open(io.BytesIO(du_lieu)).save(icon, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        for cu in os.listdir(DU_LIEU_GOC):  # dọn biểu tượng của logo cũ
            if cu.startswith("logo") and cu.endswith(".ico") and os.path.join(DU_LIEU_GOC, cu) != icon:
                try:
                    os.remove(os.path.join(DU_LIEU_GOC, cu))
                except OSError:
                    pass
    return icon


def _thu_muc_dac_biet(ten):
    import win32com.client
    return win32com.client.Dispatch("WScript.Shell").SpecialFolders(ten)


def _tao_lnk(thu_muc_dich, ten):
    import win32com.client
    sh = win32com.client.Dispatch("WScript.Shell")
    tam = os.path.join(thu_muc_dich, "tlcv.tam.lnk")  # WshShortcut không lưu được tên có dấu
    lt = sh.CreateShortcut(tam)
    if getattr(sys, "frozen", False):  # bản cài đặt: chạy tệp .exe của bộ cài
        lt.TargetPath, lt.Arguments = sys.executable, ""
    else:
        lt.TargetPath, lt.Arguments = sys.executable, f'-X utf8 "{os.path.join(GOC, "may_chu.py")}"'
    lt.WorkingDirectory = GOC
    lt.WindowStyle = 7  # cửa sổ dòng lệnh thu nhỏ
    lt.IconLocation = _bieu_tuong()
    lt.Description = "Trợ lý công văn: tự lấy văn bản đến từ QLVB và đề xuất phân công"
    lt.Save()
    os.replace(tam, os.path.join(thu_muc_dich, ten))


TEN_HIEN = "Trợ lý công văn"
LOI_TAT = TEN_HIEN + ".lnk"
LOI_TAT_CU = "Trợ lý phân công văn.lnk"  # tên trước bản 1.5.0


def doi_ten_cu():
    """Từ 1.5.0 công cụ đổi tên thành Trợ lý công văn: thay lối tắt tên cũ bằng tên mới (giữ đúng nơi đã có), sửa tên trong mục gỡ cài đặt."""
    for noi in ("Desktop", "Programs", "Startup"):
        try:
            p = os.path.join(_thu_muc_dac_biet(noi), LOI_TAT_CU)
            if os.path.exists(p):
                _tao_lnk(_thu_muc_dac_biet(noi), LOI_TAT)
                os.unlink(p)
        except Exception as e:
            print("Không đổi được lối tắt cũ:", type(e).__name__)
    if getattr(sys, "frozen", False):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall\TroLyPhanCongVan", 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, TEN_HIEN)
                winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, PHIEN_BAN)
        except OSError:
            pass


def tao_loi_tat():
    """Đặt (hoặc cập nhật) lối tắt ngoài màn hình nền và, nếu đang bật, trong thư mục Khởi động, trỏ đúng thư mục hiện tại."""
    doi_ten_cu()
    try:
        _tao_lnk(_thu_muc_dac_biet("Desktop"), LOI_TAT)
        if khoi_dong_cung_may():
            _tao_lnk(_thu_muc_dac_biet("Startup"), LOI_TAT)
    except Exception as e:
        print("Không tạo được lối tắt:", type(e).__name__)


def khoi_dong_cung_may():
    try:
        return any(os.path.exists(os.path.join(_thu_muc_dac_biet("Startup"), t)) for t in (LOI_TAT, LOI_TAT_CU))
    except Exception:
        return False


def luu_thiet_lap(moi):
    with khoa_ghi:
        t = json.load(open(THIET_LAP, encoding="utf-8")) if os.path.exists(THIET_LAP) else {}
        if "chu_ky_phut" in moi:
            t["chu_ky_phut"] = min(60, max(3, int(moi["chu_ky_phut"])))
        if "tu_kiem_tra_cap_nhat" in moi:
            t["tu_kiem_tra_cap_nhat"] = bool(moi["tu_kiem_tra_cap_nhat"])
        if "tu_chuyen" in moi:
            t["tu_chuyen"] = moi["tu_chuyen"] is True
        with open(THIET_LAP, "w", encoding="utf-8") as f:
            json.dump(t, f, ensure_ascii=False, indent=2)
    if "khoi_dong_cung_may" in moi:
        if KIEM_THU:
            raise Loi("Không đổi được khi đang kiểm thử.")
        if moi["khoi_dong_cung_may"]:
            _tao_lnk(_thu_muc_dac_biet("Startup"), LOI_TAT)
        else:
            for t in (LOI_TAT, LOI_TAT_CU):
                p = os.path.join(_thu_muc_dac_biet("Startup"), t)
                if os.path.exists(p):
                    os.unlink(p)


CAP = dict(phien_ban=PHIEN_BAN, moi="", co_moi=False, ngay="", ghi_chu="", can_ban_cai=False, loai="", thong_diep="", luc="")
khoa_cap = threading.Lock()


def ban_cai():
    """Phiên bản bộ cài (Python và thư viện đi kèm), nếu chạy từ bản cài đặt."""
    try:
        with open(os.path.join(GOC, "ban_cai_dat.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def cho_phep_cap_nhat():
    return not KIEM_THU or bool(os.environ.get("TLCV_NGUON_CAP_NHAT"))


def kiem_tra_cap_nhat():
    if not cho_phep_cap_nhat():
        raise Loi("Không kiểm tra cập nhật khi đang kiểm thử.")
    luc = datetime.now().strftime("%H:%M ngày %d/%m")
    try:
        kq = cap_nhat.kiem_tra()
    except cap_nhat.LoiCapNhat as e:
        CAP.update(loai="loi", thong_diep=str(e), luc=luc)
        raise Loi(str(e))
    can = bool(kq["co_moi"] and kq["ban_cai_toi_thieu"] and cap_nhat.so(kq["ban_cai_toi_thieu"]) > cap_nhat.so(ban_cai() or PHIEN_BAN))
    CAP.update(moi=kq["moi"], co_moi=kq["co_moi"], ngay=kq["ngay"], ghi_chu=kq["ghi_chu"], can_ban_cai=can, loai="ok", luc=luc,
               thong_diep=(f"Có phiên bản mới {kq['moi']}." if kq["co_moi"] else "Đang dùng phiên bản mới nhất."))
    return kq


GIAM_SAT_PY = r"""
# Canh chừng sau khi cập nhật: bản mới không chạy được trong 60 giây thì khôi phục bản trước và chạy lại.
import ctypes, json, os, shutil, subprocess, sys, time, urllib.request
goc, cong, lenh, pid_cu = sys.argv[1], int(sys.argv[2]), json.loads(sys.argv[3]), int(sys.argv[4])
k32 = ctypes.windll.kernel32
h = k32.OpenProcess(0x00100000, False, pid_cu)  # đợi tiến trình cũ thoát hẳn, kẻo nhầm nó là bản mới
if h:
    k32.WaitForSingleObject(h, 30000)
    k32.CloseHandle(h)
han = time.time() + 60  # mốc theo đồng hồ: trên Windows mỗi lần thử cổng chưa mở mất vài giây
while time.time() < han:
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{cong}/", timeout=2); sys.exit(0)
    except Exception:
        time.sleep(0.5)
bt = os.path.join(goc, "_ban_truoc")
if os.path.isdir(bt):
    for g, _, ts in os.walk(bt):
        for t in ts:
            n = os.path.join(g, t); d = os.path.join(goc, os.path.relpath(n, bt))
            os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy2(n, d)
    with open(os.path.join(goc, "_cap_nhat_loi.txt"), "w", encoding="utf-8") as f:
        f.write("Bản mới không khởi động được; đã tự khôi phục bản trước.")
    shutil.rmtree(bt, ignore_errors=True)
subprocess.Popen(lenh, cwd=goc, creationflags=0x10)
"""


def lenh_chay():
    if getattr(sys, "frozen", False):
        return [sys.executable, "--sau-cap-nhat", "--khong-mo"]
    return [sys.executable, "-X", "utf8", os.path.join(GOC, "may_chu.py"), "--sau-cap-nhat", "--khong-mo"]


def khoi_dong_lai(giam_sat=True):
    """Chạy tiến trình mới (đợi cổng trống), kèm tiến trình canh chừng, rồi thoát tiến trình hiện tại."""
    an = 0x08000000 if (KIEM_THU or getattr(sys, "frozen", False)) else 0x10  # bản cài chạy nền; bản mã nguồn: cửa sổ dòng lệnh mới
    si = subprocess.STARTUPINFO()
    if not KIEM_THU:
        si.dwFlags |= 1
        si.wShowWindow = 7  # thu nhỏ
    lenh = lenh_chay()
    subprocess.Popen(lenh, cwd=GOC, creationflags=an, startupinfo=si, close_fds=True)
    if giam_sat:
        os.makedirs(DU_LIEU_GOC, exist_ok=True)
        gs = os.path.join(DU_LIEU_GOC, "_giam_sat.py")
        with open(gs, "w", encoding="utf-8") as f:
            f.write(GIAM_SAT_PY)
        chay_gs = [sys.executable, "--chay-tep", gs] if getattr(sys, "frozen", False) else [sys.executable, gs]
        subprocess.Popen(chay_gs + [GOC, str(CONG), json.dumps(lenh), str(os.getpid())], cwd=GOC, creationflags=0x08000000, close_fds=True)
    threading.Timer(1.0, lambda: os._exit(0)).start()


def ap_dung_cap_nhat():
    if not khoa_cap.acquire(blocking=False):
        raise Loi("Đang cập nhật, chờ một chút.")
    try:
        kq = kiem_tra_cap_nhat()
        if not kq["co_moi"]:
            raise Loi("Đang dùng phiên bản mới nhất.")
        if CAP["can_ban_cai"]:
            raise Loi(f"Phiên bản {kq['moi']} cần cài bằng bộ cài mới. Tải bộ cài trên trang GitHub của công cụ.")
        try:
            moi = cap_nhat.ap_dung(GOC, kq["ban_ke"])
        except cap_nhat.LoiCapNhat as e:
            raise Loi(str(e))
        ghi_nhat_ky(f"cap_nhat | {PHIEN_BAN} -> {moi}")
        khoi_dong_lai()
        return dict(ok=True, moi=moi)
    finally:
        khoa_cap.release()


def quay_lai_ban_truoc():
    try:
        v = cap_nhat.quay_lai(GOC)
    except cap_nhat.LoiCapNhat as e:
        raise Loi(str(e))
    ghi_nhat_ky(f"quay_lai | {PHIEN_BAN} -> {v}")
    khoi_dong_lai(giam_sat=False)
    return dict(ok=True, ve=v)


def vong_cap_nhat():
    time.sleep(20)
    while True:
        if thiet_lap()["tu_kiem_tra_cap_nhat"]:
            try:
                kiem_tra_cap_nhat()
            except Exception:
                pass
        time.sleep(6 * 3600)


def tinh_trang_chuyen(d):
    kq = (d.get("doi_chieu") or {}).get("kq")
    if d["trang_thai"] == "tra_lai":
        return "Bị trả lại hoặc thu hồi trên QLVB"
    if d["trang_thai"] != "xong":
        return "Chưa"
    if kq == "cong_cu" or (d["qd"].get("chuyen") or {}).get("tt") == "xong":
        return "Có (công cụ chuyển, QLVB báo thành công)"
    if kq == "da_xu_ly":
        return "Có (thấy trong mục Đã xử lý trên QLVB)"
    if kq == "khong_thay":
        return "Chưa xác định (không thấy trong Đã xử lý, Trả lại)"
    return "Có (công cụ tự nhận biết)" if d["qd"].get("tu_dong_xong") else "Có"


def thong_ke_de_xuat():
    """Độ chính xác của đề xuất: so đơn vị chủ trì công cụ đề xuất (dx) với đơn vị bạn đã duyệt (qd).
    Chỉ đếm, không có nội dung công văn ngoài trích yếu của các lần phải sửa gần nhất (để mở lại phiếu)."""
    from datetime import timedelta
    c = csdl()
    try:
        rows = c.execute("SELECT id, tt, dx, qd FROM cv WHERE qd IS NOT NULL").fetchall()
    finally:
        c.close()
    ten = {d["ma"]: d.get("ngan") or d["ten"] for d in don_vi()}
    tong = dict(n=0, dung=0, khong_dx=0, ph_n=0, ph_dung=0)
    muc = {k: dict(n=0, dung=0) for k in ("ro", "xem", "thieu")}
    theo_dv, tuan, sua = {}, {}, []
    hom_nay = date.today()
    dau_tuan = hom_nay - timedelta(days=hom_nay.weekday())
    for r in rows:
        dx, qd, tt = json.loads(r["dx"]), json.loads(r["qd"]), json.loads(r["tt"])
        dct, qct, m = dx.get("chu_tri", ""), qd.get("chu_tri", ""), dx.get("muc", "thieu")
        dung = bool(dct) and dct == qct
        tong["n"] += 1
        tong["dung"] += dung
        tong["khong_dx"] += not dct
        mm = muc.setdefault(m, dict(n=0, dung=0))
        mm["n"] += 1
        mm["dung"] += dung
        if dct:
            t = theo_dv.setdefault(dct, dict(ma=dct, ten=ten.get(dct, dct), n=0, dung=0, sang={}))
            t["n"] += 1
            t["dung"] += dung
            if not dung:
                t["sang"][qct] = t["sang"].get(qct, 0) + 1
        if dung:
            tong["ph_n"] += 1
            tong["ph_dung"] += set(dx.get("phoi_hop") or []) == set(qd.get("phoi_hop") or [])
        try:
            ngay = datetime.fromisoformat(qd.get("luc", "")).date()
        except ValueError:
            ngay = None
        if ngay:
            so_tuan = (dau_tuan - (ngay - timedelta(days=ngay.weekday()))).days // 7
            if 0 <= so_tuan < 8:
                w = tuan.setdefault(so_tuan, dict(n=0, dung=0))
                w["n"] += 1
                w["dung"] += dung
        if dct and not dung:
            sua.append(dict(id=r["id"], trich_yeu=tt.get("trich_yeu", "")[:200], de_xuat=ten.get(dct, dct), da_giao=ten.get(qct, qct), luc=qd.get("luc", ""), muc=m))
    for t in theo_dv.values():
        t["sang"] = [dict(ten=ten.get(k, k), n=v) for k, v in sorted(t["sang"].items(), key=lambda x: -x[1])[:3]]
    cac_tuan = []
    for k in range(7, -1, -1):
        bd = dau_tuan - timedelta(days=7 * k)
        w = tuan.get(k, dict(n=0, dung=0))
        cac_tuan.append(dict(tu=bd.isoformat(), n=w["n"], dung=w["dung"]))
    sua.sort(key=lambda x: x["luc"], reverse=True)
    return dict(tong=tong, muc=muc, theo_dv=sorted(theo_dv.values(), key=lambda t: -t["n"]), tuan=cac_tuan, sua=sua[:20])


def xuat_excel():
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    c = csdl()
    ds = [dong_ra(r) for r in c.execute("SELECT * FROM cv WHERE qd IS NOT NULL ORDER BY id").fetchall()]
    c.close()
    ten = {d["ma"]: d["ten"] for d in don_vi()}
    wb = Workbook()
    ws = wb.active
    ws.title = "Phân công"
    cot = [("STT", 6), ("Số, ký hiệu", 20), ("Ngày văn bản", 13), ("Nơi ban hành", 28), ("Trích yếu", 60), ("Chủ trì", 30),
           ("Phối hợp", 34), ("Hạn", 13), ("Ý kiến chuyển", 50), ("Đã chuyển trên QLVB", 14)]
    ws.append([t for t, _ in cot])
    ds.sort(key=lambda d: (list(ten).index(d["qd"]["chu_tri"]), d["qd"]["han"] or "9999"))
    for n, d in enumerate(ds, 1):
        q = d["qd"]
        ws.append([n, "/".join(x for x in (d["so"], d["ky_hieu"]) if x), d["ngay"], d["co_quan"], d["trich_yeu"], ten[q["chu_tri"]],
                   "; ".join(ten[p] for p in q["phoi_hop"]), q["han"], q["y_kien"], tinh_trang_chuyen(d)])
    for i, (_, r) in enumerate(cot):
        ws.column_dimensions[chr(65 + i)].width = r
    for h in ws.iter_rows():
        for o in h:
            o.alignment = Alignment(wrap_text=True, vertical="top")
            if isinstance(o.value, str):
                o.data_type = "s"  # trích yếu bắt đầu bằng "=" không được hiểu là công thức
    for o in ws[1]:
        o.font, o.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F4E5F")
    ws.freeze_panes, ws.auto_filter.ref = "A2", ws.dimensions
    ws.page_setup.orientation, ws.page_setup.paperSize, ws.page_setup.fitToHeight = "landscape", 9, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"
    # Thống kê theo đơn vị: số văn bản chủ trì, phối hợp, có hạn, đã quá hạn, đã chuyển
    tk = wb.create_sheet("Thống kê")
    tk.append(["Đơn vị", "Chủ trì", "Phối hợp", "Có hạn", "Đã quá hạn", "Đã chuyển trên QLVB"])
    hn, tong = date.today().isoformat(), [0, 0, 0, 0, 0]
    for ma, t in ten.items():
        ct = [d for d in ds if d["qd"]["chu_tri"] == ma]
        ph = sum(1 for d in ds if ma in d["qd"]["phoi_hop"])
        if not ct and not ph:
            continue
        co_han = [d for d in ct if d["qd"]["han"]]
        dong = [len(ct), ph, len(co_han), sum(1 for d in co_han if d["qd"]["han"] < hn), sum(1 for d in ct if d["trang_thai"] == "xong")]
        tong = [a + b for a, b in zip(tong, dong)]
        tk.append([t, *dong])
    tk.append(["Tổng", *tong])
    for o in tk[1]:
        o.font, o.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F4E5F")
    for o in tk[tk.max_row]:
        o.font = Font(bold=True)
    tk.column_dimensions["A"].width = 44
    for c in "BCDEF":
        tk.column_dimensions[c].width = 14
    tk.freeze_panes = "A2"
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def doc_excel(du_lieu):
    from openpyxl import load_workbook
    try:
        ws = load_workbook(io.BytesIO(du_lieu), read_only=True, data_only=True).active
        ra = []
        for h in ws.iter_rows(max_row=3000, max_col=40, values_only=True):
            d = ["" if o is None else o.strftime("%d/%m/%Y") if hasattr(o, "strftime") else str(o) for o in h]
            if any(x.strip() for x in d):
                ra.append(d)
        return ra
    except Exception:
        raise Loi("Không đọc được tệp Excel. Cần tệp .xlsx.")


class MayChu(ThreadingHTTPServer):
    """Chiếm cổng độc quyền. Mặc định HTTPServer bật SO_REUSEADDR; trên Windows tùy chọn đó cho phép tiến trình thứ hai
    nghe cùng cổng, nên trước 1.8.2 bấm lối tắt khi công cụ đang chạy là có hai bản chạy song song (cùng tự lấy QLVB)."""
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class XuLy(BaseHTTPRequestHandler):
    server_version, sys_version = "TLCV", ""

    def log_message(self, *a):
        pass

    def _gui(self, ma, du_lieu, kieu="application/json; charset=utf-8", them=()):
        if not isinstance(du_lieu, bytes):
            du_lieu = json.dumps(du_lieu, ensure_ascii=False).encode()
        self.send_response(ma)
        for k, v in them:
            self.send_header(k, v)
        for k, v in (("Content-Type", kieu), ("Content-Length", str(len(du_lieu))), ("Cache-Control", "no-store"),
                     ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer"),
                     ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-" + KHOA +
                      "'; connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(du_lieu)

    def _phien(self):
        for phan in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = phan.strip().partition("=")
            if k == TEN_COOKIE:
                return v
        return ""

    def _da_dang_nhap(self):
        return TK.con_han(self._phien())

    def _chan(self, can_khoa=True, can_dang_nhap=True):
        """Chặn trang web khác trên trình duyệt gọi vào công cụ này; chặn khi chưa đăng nhập."""
        if self.headers.get("Host") not in (f"127.0.0.1:{CONG}", f"localhost:{CONG}"):
            self._gui(403, dict(loi="Từ chối."))
            return True
        if can_khoa and not secrets.compare_digest(self.headers.get("X-Khoa", ""), KHOA):
            self._gui(403, dict(loi="Phiên đã cũ. Tải lại trang."))
            return True
        if can_dang_nhap and not self._da_dang_nhap():
            self._gui(401, dict(loi="Phiên đăng nhập đã hết. Đăng nhập lại.", can_dang_nhap=True))
            return True
        return False

    def _chay(self, viec):
        try:
            self._gui(200, viec())
        except Loi as e:
            self._gui(400, dict(loi=str(e)))
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            self._gui(400, dict(loi="Dữ liệu gửi lên không hợp lệ."))
        except Exception:
            ghi_loi_he_thong(*sys.exc_info())
            self._gui(500, dict(loi="Có lỗi trong công cụ. Chi tiết ghi trong tệp loi.txt của thư mục dữ liệu."))

    def do_GET(self):
        u = urlparse(self.path)
        if self._chan(u.path != "/", u.path != "/"):
            return
        if u.path == "/":
            dn = self._da_dang_nhap()
            with open(os.path.join(GOC, "giao_dien.html" if dn else "dang_nhap.html"), encoding="utf-8") as f:
                trang = f.read()
            uri, the = logo_uri()
            trang = (trang.replace("__KHOA__", KHOA).replace("__FAVICON__", uri).replace("<!--LOGO-->", the)
                     .replace("__TAC_GIA__", TAC_GIA).replace("__PHIEN_BAN__", PHIEN_BAN).replace("__NEN__", "" if dn else nen_dang_nhap()))
            return self._gui(200, trang.encode(), "text/html; charset=utf-8")
        if u.path == "/api/tai-khoan":
            return self._gui(200, TK.thong_tin())
        if u.path == "/api/ds":
            def lay():
                c = csdl()
                try:
                    return dict(don_vi=don_vi(), ds=[dong_ra(r) for r in c.execute("SELECT * FROM cv ORDER BY id").fetchall()],
                                ho_so=ho_so(), cac_ho_so=HO_SO, nguoi_nhan=nguoi_nhan_qlvb(), tu_dong=not KIEM_THU or bool(os.environ.get("TLCV_HTML_GIA")),
                                tu_chuyen=thiet_lap()["tu_chuyen"])
                finally:
                    c.close()
            return self._chay(lay)
        if u.path == "/api/keo":
            return self._gui(200, dict(KEO, chu_ky_phut=thiet_lap()["chu_ky_phut"]))
        if u.path == "/api/dien-san":
            return self._gui(200, DIEN)
        if u.path == "/api/cap-nhat":
            loi = ""
            p = os.path.join(GOC, "_cap_nhat_loi.txt")
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    loi = f.read()
            return self._gui(200, dict(CAP, co_ban_truoc=cap_nhat.co_ban_truoc(GOC), cho_phep=cho_phep_cap_nhat(), loi_lan_truoc=loi))
        if u.path == "/api/thiet-lap":
            return self._chay(lambda: dict(chu_ky_phut=thiet_lap()["chu_ky_phut"], khoi_dong_cung_may=False if KIEM_THU else khoi_dong_cung_may(),
                                           tu_kiem_tra_cap_nhat=thiet_lap()["tu_kiem_tra_cap_nhat"], tu_chuyen=thiet_lap()["tu_chuyen"], phien_ban=PHIEN_BAN))
        if u.path == "/api/chuyen":
            return self._gui(200, dict(CHUYEN, hang=len(HANG_CHUYEN), tu_chuyen=thiet_lap()["tu_chuyen"]))
        if u.path == "/api/thong-ke":
            return self._chay(thong_ke_de_xuat)
        if u.path == "/api/xuat":
            return self._gui(200, xuat_excel(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        if u.path == "/api/tep":
            c = csdl()
            i = parse_qs(u.query).get("id", ["0"])[0]
            r = c.execute("SELECT tep FROM cv WHERE id=?", (int(i) if i.isdigit() else 0,)).fetchone()
            c.close()
            if r and r["tep"]:
                with open(os.path.join(thu_muc_tep(), r["tep"]), "rb") as f:
                    return self._gui(200, f.read(), DUOI[os.path.splitext(r["tep"])[1]])
        self._gui(404, dict(loi="Không có."))

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > TOI_DA:
            self.close_connection = True
            return self._gui(413, dict(loi="Tệp lớn hơn 60 MB."))
        than = self.rfile.read(n)
        d = urlparse(self.path).path
        if self._chan(can_dang_nhap=d != "/api/dang-nhap"):
            return
        if d == "/api/dang-nhap":
            try:
                j = json.loads(than)
                ma = TK.dang_nhap(str(j.get("ten", ""))[:100], str(j.get("mat_khau", ""))[:200])
            except dang_nhap.LoiDangNhap as e:
                ghi_nhat_ky("dang_nhap | sai")
                return self._gui(400, dict(loi=str(e)))
            except (ValueError, AttributeError):
                return self._gui(400, dict(loi="Dữ liệu gửi lên không hợp lệ."))
            ghi_nhat_ky("dang_nhap | đúng")
            return self._gui(200, dict(ok=True), them=[("Set-Cookie", f"{TEN_COOKIE}={ma}; Path=/; HttpOnly; SameSite=Strict; Max-Age={dang_nhap.THOI_HAN}")])
        if d == "/api/dang-xuat":
            TK.huy(self._phien())
            return self._gui(200, dict(ok=True), them=[("Set-Cookie", f"{TEN_COOKIE}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0")])
        if d == "/api/doi-mat-khau":
            try:
                j = json.loads(than)
                TK.doi_mat_khau(str(j.get("cu", ""))[:200], str(j.get("moi", ""))[:200], giu_phien=self._phien())
            except dang_nhap.LoiDangNhap as e:
                return self._gui(400, dict(loi=str(e)))
            except (ValueError, AttributeError):
                return self._gui(400, dict(loi="Dữ liệu gửi lên không hợp lệ."))
            ghi_nhat_ky("doi_mat_khau | đã đổi")
            return self._gui(200, dict(ok=True))
        if d == "/api/logo":
            return self._chay(lambda: doi_logo(str(json.loads(than).get("anh") or "")))
        if d == "/api/tep":
            return self._chay(lambda: nhan_tep(unquote(self.headers.get("X-Ten-Tep", "")), than))
        if d == "/api/doc-excel":
            return self._chay(lambda: dict(dong=doc_excel(than)))

        def lam():
            j = json.loads(than)
            if d == "/api/bang":
                return nhan_bang(j["dong"])
            if d == "/api/keo":
                return dict(bat_dau=keo_ngay())
            if d == "/api/dien-san":
                return dien_san_ngay(j["id"])
            if d == "/api/cap-nhat":
                hd = j.get("hanh_dong")
                if hd == "kiem_tra":
                    kiem_tra_cap_nhat()
                    return dict(CAP)
                if hd == "ap_dung":
                    return ap_dung_cap_nhat()
                if hd == "quay_lai":
                    return quay_lai_ban_truoc()
                if hd == "da_xem_loi":
                    p = os.path.join(GOC, "_cap_nhat_loi.txt")
                    if os.path.exists(p):
                        os.remove(p)
                    return dict(ok=True)
                raise Loi("Không có chức năng này.")
            if d == "/api/tat":  # nút Tắt công cụ: trả lời xong mới thoát
                ghi_nhat_ky("tat | người dùng tắt công cụ")
                threading.Timer(0.6, lambda: os._exit(0)).start()
                return dict(ok=True)
            if d == "/api/mo-chrome":
                if not KIEM_THU:
                    mo_chrome()
                return dict(ok=True)
            if d == "/api/thiet-lap":
                luu_thiet_lap(j)
                return dict(ok=True)
            if d == "/api/ho-so":
                doi_ho_so(str(j["ho_so"]))
                return dict(ok=True)
            if d == "/api/duyet":
                duyet(j["ds"])
                if thiet_lap()["tu_chuyen"]:
                    return dict(ok=True, xep_chuyen=xep_chuyen([x["id"] for x in j["ds"]]))
            elif d == "/api/chuyen":
                return dict(ok=True, xep_chuyen=xep_chuyen([j["id"]]))
            elif d == "/api/trang-thai":
                doi_trang_thai(j["ids"], j["trang_thai"])
            elif d == "/api/don-vi":
                luu_don_vi(j["don_vi"])
            elif d == "/api/tinh-lai":
                tinh_lai()
            else:
                raise Loi("Không có chức năng này.")
            return dict(ok=True)
        self._chay(lam)


def ghi_loi_he_thong(loai, gia_tri, tb):
    """Bản cài chạy nền, không có cửa sổ dòng lệnh: mọi lỗi bất ngờ được ghi ra du_lieu/loi.txt."""
    import traceback
    try:
        os.makedirs(DU_LIEU_GOC, exist_ok=True)
        p = os.path.join(DU_LIEU_GOC, "loi.txt")
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"--- {datetime.now().isoformat(timespec='seconds')} phiên bản {PHIEN_BAN}\n" + "".join(traceback.format_exception(loai, gia_tri, tb)) + "\n")
        if os.path.getsize(p) > 1_000_000:
            with open(p, encoding="utf-8") as f:
                cuoi = f.read()[-500_000:]
            with open(p, "w", encoding="utf-8") as f:
                f.write(cuoi)
    except OSError:
        pass


sys.excepthook = ghi_loi_he_thong
threading.excepthook = lambda a: ghi_loi_he_thong(a.exc_type, a.exc_value, a.exc_traceback)


if __name__ == "__main__":
    if "--sau-cap-nhat" in sys.argv:  # vừa cập nhật: đợi tiến trình cũ trả cổng
        for _ in range(60):
            if not cong_mo(CONG):
                break
            time.sleep(0.5)
    chuan_bi_cau_hinh()
    if not KIEM_THU and chuyen_du_lieu_cu():
        print("Đã chuyển dữ liệu cũ sang hồ sơ UBND phường.")
        khoi_tao()
        tinh_lai()
    khoi_tao()
    try:
        may = MayChu(("127.0.0.1", CONG), XuLy)
    except OSError:
        print("Công cụ đang chạy sẵn.")
        if not KIEM_THU:
            mo_chrome()
        sys.exit(0)
    if getattr(sys, "frozen", False) and not KIEM_THU:  # bản cài: giấu cửa sổ dòng lệnh (bộ cài cũ còn có), đóng nhầm là mất kết nối
        try:
            import ctypes
            cs = ctypes.windll.kernel32.GetConsoleWindow()
            if cs:
                ctypes.windll.user32.ShowWindow(cs, 0)
        except Exception:
            pass
    print(f"Trợ lý công văn {PHIEN_BAN} đang chạy tại {TRANG_CONG_CU}  (hồ sơ: {HO_SO[ho_so()]})\nĐóng cửa sổ này hoặc bấm Tắt công cụ trong giao diện để tắt.")
    if not KIEM_THU:
        tao_loi_tat()
        if "--khong-mo" not in sys.argv:
            mo_chrome(moi=True)
        threading.Thread(target=vong_tu_dong, daemon=True).start()
        threading.Thread(target=vong_cap_nhat, daemon=True).start()
    if not KIEM_THU or os.environ.get("TLCV_GIA_CHUYEN"):
        threading.Thread(target=vong_chuyen, daemon=True).start()
    elif os.environ.get("TLCV_HTML_GIA"):
        pass  # kiểm thử /api/keo bằng trang giả, không chạy vòng tự động
    may.serve_forever()
