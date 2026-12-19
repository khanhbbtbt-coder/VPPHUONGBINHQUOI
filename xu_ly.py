"""Đọc công văn, trích thông tin, đề xuất đơn vị. Chạy hoàn toàn trên máy, không gọi mạng."""
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unicodedata
from datetime import date

import pymupdf

TRANG_OCR_TOI_DA = int(os.environ.get("TLCV_TRANG_OCR", "30"))  # bản scan: nhận chữ tối đa 30 trang (trước 1.8.0 là 6)
GOC_XL = os.path.dirname(os.path.abspath(__file__))
TESS_KEM = os.path.join(GOC_XL, "tesseract", "tesseract.exe")  # Tesseract đi kèm bộ cài từ 1.8.0
_khoa_ocr = threading.BoundedSemaphore(2)  # tối đa 2 trang OCR cùng lúc để máy không bị treo


def bo_dau(s):
    s = unicodedata.normalize("NFD", s.replace("Đ", "D").replace("đ", "d"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9/.-]+", " ", s)).strip()


def gon(s):
    return re.sub(r"\s+", " ", s or "").strip()


# ---------- Đọc tệp ----------
def _tesseract():
    """Ưu tiên bản đi kèm công cụ; không có thì dùng bản đã cài trên máy."""
    if os.path.exists(TESS_KEM) and not os.environ.get("TLCV_BO_TESS_KEM"):
        return TESS_KEM
    for p in (shutil.which("tesseract"), r"C:\Program Files\Tesseract-OCR\tesseract.exe"):
        if p and os.path.exists(p):
            return p
    return None


def co_ocr():
    return _tesseract() is not None


def _ocr(anh):
    exe = _tesseract()
    if not exe:
        raise ValueError("Tệp là bản scan nhưng máy chưa có bộ nhận dạng chữ Tesseract. Cài lại bằng bộ cài từ bản 1.8.0 (có kèm Tesseract).")
    env = {**os.environ, "OMP_THREAD_LIMIT": "2"}
    if exe == TESS_KEM:
        env["TESSDATA_PREFIX"] = os.path.join(GOC_XL, "tesseract", "tessdata")
    with _khoa_ocr:
        r = subprocess.run([exe, anh, "-", "-l", "vie", "--psm", "4"], capture_output=True, timeout=120,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), env=env)
    if r.returncode:
        raise ValueError("Không nhận dạng được chữ trong bản scan.")
    return r.stdout.decode("utf-8", "ignore")


def doc_tep(duong_dan):
    """Trả về dict: chu, so_trang, da_doc, scan."""
    duoi = os.path.splitext(duong_dan)[1].lower()
    if duoi == ".docx":
        import docx
        d = docx.Document(duong_dan)
        o = [c.text for t in d.tables[:2] for h in t.rows for c in h.cells]
        return dict(chu="\n".join(o + [p.text for p in d.paragraphs]), so_trang=None, da_doc=None, scan=False)
    if duoi in (".png", ".jpg", ".jpeg", ".tif", ".tiff"):
        return dict(chu=_ocr(duong_dan), so_trang=1, da_doc=1, scan=True)
    if duoi != ".pdf":
        raise ValueError("Chỉ đọc được PDF, DOCX và ảnh. Tệp .doc cần lưu lại thành .docx.")
    chu, anh, da_doc = [], {}, 0
    with open(duong_dan, "rb") as f:
        du_lieu = f.read()  # mở từ bộ nhớ: tệp hỏng không bị giữ khóa trên Windows
    try:
        with pymupdf.open(stream=du_lieu, filetype="pdf") as d:
            if d.needs_pass:
                raise ValueError("Tệp PDF đặt mật khẩu, không đọc được.")
            so_trang = len(d)
            for trang in d:
                t = trang.get_text()
                if len(t.strip()) < 150 and trang.get_images():  # bản scan: chỉ có dòng chữ ký số "SAO Y..."
                    if len(anh) >= TRANG_OCR_TOI_DA:
                        break  # các trang sau không tính là đã đọc
                    fd, tam = tempfile.mkstemp(suffix=".png")
                    os.close(fd)
                    trang.get_pixmap(dpi=200).save(tam)  # pymupdf không an toàn đa luồng: dựng ảnh lần lượt
                    anh[len(chu)] = tam
                    t = ""
                da_doc += 1
                chu.append(t)
        if anh:  # nhận chữ 2 trang cùng lúc, giữ đúng thứ tự trang
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(2) as ex:
                for i, t in zip(anh, ex.map(_ocr, anh.values())):
                    chu[i] = t
        return dict(chu="\n".join(chu), so_trang=so_trang, da_doc=da_doc, scan=bool(anh))
    finally:
        for tam in anh.values():
            try:
                os.unlink(tam)
            except OSError:
                pass


# ---------- Trích thông tin ----------
QUOC_HIEU = re.compile(r"C[ỘO]NG\s+H[ÒO][ÀA]?\s+X[ÃA].*|Đ[ộo]c\s+l[ậa]p.*|ĐẢNG CỘNG SẢN VIỆT NAM.*", re.I)
LOAI = ["QUYẾT ĐỊNH", "KẾ HOẠCH", "THÔNG BÁO", "BÁO CÁO", "GIẤY MỜI", "THƯ MỜI", "CHỈ THỊ", "HƯỚNG DẪN",
        "TỜ TRÌNH", "CÔNG ĐIỆN", "KẾT LUẬN", "CHƯƠNG TRÌNH", "NGHỊ QUYẾT", "PHƯƠNG ÁN"]
DIA_DANH_NGAY = re.compile(r"[A-ZĐ][^\n,.;:]{2,40},\s*ngày.{0,14}tháng.{0,14}năm", re.I)
HET_TRICH_YEU = re.compile(
    r"^\s*(K[íi]nh [Gg][ửu]i|Căn cứ|Thực hiện|Nhằm|Ngày \d|Thành phần|I\.|1\.|\(|_{3,}|-{3,}|\*|S[ốo]\s*[:.]"
    r"|C[ỘO]NG H|CỘNG H|Đ[ộo]c l[ậa]p|[ỦU]Y BAN NH|CH[ỦU] T[ỊI]CH|Tháng)")


def _gom(dong, ra, toi_da):
    """Gom các dòng nối tiếp của trích yếu; dòng trống chỉ là chỗ ngắt nếu dòng sau viết hoa đầu câu."""
    for j, e in enumerate(dong[:toi_da]):
        e = e.strip()
        if HET_TRICH_YEU.match(e) or re.match(DIA_DANH_NGAY.pattern, e):
            break
        if not e:
            sau = next((x.strip() for x in dong[j + 1:] if x.strip()), "")
            if len(" ".join(ra)) > 25 and not sau[:1].islower():
                break
            continue
        m = DIA_DANH_NGAY.search(e)
        ra.append(e[:m.start()] if m else e)
        if m:
            break
    return gon(QUOC_HIEU.sub("", " ".join(ra)))


def _trich_yeu(dong):
    for i, d in enumerate(dong[:45]):
        if re.match(r"^\s*(Kính gửi|Căn cứ)", d):
            break
        m = re.match(r"^\s*V/v\b\s*:?\s*(.*)", d, re.I)
        if m or re.match(r"^\s*Về\s+[a-zà-ỹđ]", d):
            return _gom(dong[i + 1:], [m.group(1) if m else d.strip()], 11)
    for i, d in enumerate(dong[:45]):
        if d.strip().upper() in LOAI:
            ty = _gom(dong[i + 1:], [], 10)
            if ty:
                return d.strip().capitalize() + ": " + ty
    return ""


def _so_ky_hieu(dong):
    for i, d in enumerate(dong[:30]):
        m = re.match(r"^\s*S[ốóòôoáàâ]\s*[:.]?\s*(.*)$", d)
        if not m:
            continue
        s = m.group(1)
        if not re.search(r"[A-ZĐ]{2}", s) and i + 2 < len(dong):
            s += " " + dong[i + 1] + " " + dong[i + 2]
        kh = re.search(r"([A-ZĐƯ][A-ZĐƯ0-9&]+(?:[-/][A-ZĐƯ0-9&]+)*)", QUOC_HIEU.sub("", s).split("Bình Quới")[0])
        if not kh:
            continue
        so = re.match(r"\s*(\d{1,6})\s*/?\s*$", s[:kh.start()])
        return (so.group(1) if so else ""), kh.group(1)
    return "", ""


def _co_quan(dong):
    ra = []
    for d in dong[:14]:
        if re.match(r"^\s*(S[ốo]\b|V/v|Về việc|Kính gửi|SAO Y)", d, re.I):
            if ra:
                break
            continue
        x = gon(re.sub(r"[_*]+", " ", QUOC_HIEU.sub("", d)))
        if len(x) > 5 and x == x.upper() and re.search(r"[^\W\d_]{2}", x) and x not in LOAI:
            ra.append(x)
        elif ra and x:
            break
    if not ra:
        return ""
    # dòng cuối là đơn vị trực tiếp ban hành; dòng đầu là cơ quan chủ quản
    for x in reversed(ra):
        if re.match(r"(SỞ|BAN|PHÒNG|VĂN PHÒNG|ĐẢNG ỦY|CÔNG AN|TRUNG TÂM|CHI CỤC|CỤC|BỘ|THANH TRA|BẢO HIỂM|TRƯỜNG|ỦY BAN|UBND)", x):
            i = ra.index(x)
            ten = " ".join(ra[i:]) if x.startswith(("PHÒNG", "VĂN PHÒNG", "BAN ")) else x
            if x.startswith("ỦY BAN NHÂN DÂN") and i + 1 < len(ra):
                ten = x + " " + ra[i + 1]
            return ten
    return ra[-1]


def _cau(chu):
    s = gon(chu)
    s = re.split(r"\bNơi nhận\s*:", s)[0]
    return [c.strip(" -+") for c in re.split(r"(?<=[.;!?])\s+(?=[A-ZĐÀ-Ỹ0-9+-])|\s(?=\d{1,2}\.\s[A-ZĐÀ-Ỹ])", s) if len(c.strip()) > 20]


NGAY = r"(?:(\d{1,2})\s*[/.-]\s*(\d{1,2})(?:\s*[/.-]\s*(20\d\d))?|(\d{1,2})\s+tháng\s+(\d{1,2})(?:\s+năm\s+(20\d\d))?)"
HAN = re.compile(r"(?:trước|chậm nhất|hạn chót|hạn cuối|thời hạn|không quá|muộn nhất)[^.;]{0,60}?(?:ngày\s*)" + NGAY, re.I)
VIEC = re.compile(r"báo cáo|gửi|hoàn thành|cung cấp|góp ý|đăng ký|cử |nộp|phản hồi|tổng hợp|triển khai|cập nhật|thực hiện", re.I)


def tim_han(cau, nam_mac_dinh):
    """Hạn sớm nhất, nguyên câu chứa hạn để đối chiếu, và các mốc khác trong văn bản."""
    kq = []
    for c in cau:
        if not VIEC.search(c) or re.match(r"^\s*(Căn cứ|Đối với các trường hợp)", c, re.I):
            continue
        for m in HAN.finditer(c):
            g = m.groups()
            ng, th, nm = (g[0], g[1], g[2]) if g[0] else (g[3], g[4], g[5])
            try:
                kq.append((date(int(nm or nam_mac_dinh), int(th), int(ng)).isoformat(), c, not nm))
            except ValueError:
                pass
    if not kq:
        return "", "", False, []
    kq.sort()
    return kq[0] + (sorted({k[0] for k in kq} - {kq[0][0]})[:4],)


LENH = re.compile(r"\b(đề nghị|yêu cầu|giao |khẩn trương|báo cáo|gửi về|rà soát|cử |góp ý|tổ chức triển khai|kính mời|tham dự|tham gia|phối hợp)", re.I)
BO_QUA = re.compile(r"^\s*(Căn cứ|Thực hiện (Công văn|Thông báo|Kế hoạch|Chỉ thị)|Kính gửi|Trân trọng|Lưu ý|Trong quá trình|Nếu có|Thành phần)", re.I)


def viec_can_lam(cau, toi_da=4):
    diem = []
    for i, c in enumerate(cau):
        if BO_QUA.match(c) or len(c) < 35:
            continue
        n = len(LENH.findall(c))
        if re.search(r"thực hiện\s*(một số|các)?\s*nội dung\s*(sau)?", c, re.I):
            n -= 2  # câu dẫn, không phải việc
        if n <= 0:
            continue
        diem.append((n + (1 if re.match(r"^\d{1,2}\.", c) else 0) + (1 if HAN.search(c) else 0), -i, c))
    chon = sorted(sorted(diem, reverse=True)[:toi_da], key=lambda x: -x[1])
    return [c if len(c) <= 320 else c[:320].rsplit(" ", 1)[0] + "…" for _, _, c in chon]


MO_DAU = re.compile(r"^\s*(Căn cứ|Thực hiện|Theo|Triển khai|Thi hành|Nhằm|Để)\b", re.I)
RAC = re.compile(r"^\s*(Kính gửi|Trân trọng|Nơi nhận|Lưu\s*:|TM\.|KT\.|CHỦ TỊCH|GIÁM ĐỐC|Ký bởi|Thời gian ký)", re.I)


def tom_tat(cau, toi_da=3, dai=650):
    """Tóm tắt trích đoạn (không dùng AI): chọn tối đa 3 câu nói văn bản yêu cầu gì, ai làm, khi nào.
    Câu mở đầu bằng 'Thực hiện Công văn... ,' hoặc 'Căn cứ... ,' được cắt bỏ phần dẫn, giữ phần yêu cầu phía sau."""
    ung = []
    for i, c in enumerate(cau):
        if RAC.match(c) or len(c) < 30:
            continue
        m = LENH.search(c)
        if MO_DAU.match(c):
            if not m:
                continue  # câu dẫn căn cứ thuần túy
            cat = c.rfind(", ", 0, m.start())
            if cat > 0:
                c = c[cat + 2:]
                c = c[0].upper() + c[1:]
        n = 2 * len(LENH.findall(c)) + (2 if HAN.search(c) else 0) + (2 if re.search(r"Thời gian|Địa điểm|lúc \d", c) else 0)
        n += 2 if i < 3 else (1 if i < 6 else 0)
        if re.search(r"thực hiện\s*(một số|các)?\s*nội dung\s*(sau)?\s*:?\s*$", c, re.I):
            n -= 1
        if n > 1:
            ung.append((n, -i, c if len(c) <= 300 else c[:300].rsplit(" ", 1)[0] + "…"))
    chon = sorted(sorted(ung, reverse=True)[:toi_da], key=lambda x: -x[1])
    ra, tong = [], 0
    for _, _, c in chon:
        if tong + len(c) > dai and ra:
            break
        ra.append(c)
        tong += len(c)
    return " ".join(ra)


def kiem_tra_mat(chu):
    """Nhận dấu mật đứng riêng một dòng ở trang đầu; văn bản chỉ NHẮC tới bí mật nhà nước thì không tính."""
    return any(re.fullmatch(r"\W*(TUYỆT\s+MẬT|TỐI\s+MẬT|MẬT)\W*", d.strip()) for d in chu.split("\n")[:60])


def phan_tich(chu, scan=False):
    chu = unicodedata.normalize("NFC", chu)
    dong = [d for d in chu.split("\n") if not d.strip().startswith("SAO Y") and "Thời gian ký:" not in d]
    dau = "\n".join(dong[:60])
    so, ky_hieu = _so_ky_hieu(dong)
    m = re.search(r"^[^\n]{0,70}?[A-ZĐ][^\n,.;:]{2,40},\s*ngày\s*(\d{1,2})\s*tháng\s*(\d{1,2})\s*năm\s*(20\d\d)\s*$", dau, re.M)
    ngay = ""
    if m:
        try:
            ngay = date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
        except ValueError:
            pass
    nam = re.search(DIA_DANH_NGAY.pattern + r"\s*(20\d\d)", dau)
    trich_yeu = _trich_yeu(dong)
    cau = [c for c in _cau("\n".join(dong)) if not re.search(r"CỘNG H|Kính gửi|ỦY BAN NHÂN DÂN THÀNH", c)]
    han, cau_han, thieu_nam, han_khac = tim_han(cau, int(nam.group(1)) if nam else date.today().year)
    khan = re.search(r"^\W*(HỎA TỐC|THƯỢNG KHẨN|KHẨN)\W*$", dau, re.M)
    hop = [gon(x) for x in re.findall(r"^\s*-?\s*((?:Thời gian|Địa điểm)\s*:\s*.{5,200})", chu, re.M)[:2]] if re.search(
        r"giấy mời|thư mời|kính mời", chu, re.I) else []
    canh_bao = []
    if scan:
        canh_bao.append("Bản scan: số, ngày và tên riêng có thể nhận sai, cần nhìn lại bản gốc.")
    thieu = [t for t, v in (("số", so), ("ngày ban hành", ngay), ("trích yếu", trich_yeu)) if not v]
    if thieu:
        canh_bao.append("Không đọc được " + ", ".join(thieu) + " (thường do đóng dấu hoặc ký số dạng hình). Xem bản gốc.")
    if han and thieu_nam:
        canh_bao.append("Hạn không ghi năm, công cụ lấy theo năm của văn bản.")
    return dict(so=so, ky_hieu=ky_hieu, ngay=ngay, co_quan=_co_quan(dong), trich_yeu=trich_yeu, han=han, han_khac=han_khac,
                cau_han=cau_han[:400], khan=khan.group(1) if khan else "", viec=hop + viec_can_lam(cau), canh_bao=canh_bao,
                tom_tat=tom_tat(cau))


# ---------- Đề xuất đơn vị ----------
def _co(tu, van_ban):
    return re.search(r"(?<![a-z0-9])" + re.escape(tu) + r"(?![a-z0-9])", van_ban) is not None


def _tu(s):
    w = [x for x in bo_dau(s).split() if len(x) > 1 and not x.isdigit()]
    return set(zip(w, w[1:]))


def tien_le(trich_yeu, lich_su):
    """Các quyết định trước đây của Chánh Văn phòng với trích yếu tương tự."""
    a, dem = _tu(trich_yeu), {}
    if len(a) < 4:
        return None
    for l in lich_su:
        b = _tu(l["trich_yeu"])
        if len(b) >= 4 and len(a & b) / len(a | b) >= 0.45:
            dem[l["chu_tri"]] = dem.get(l["chu_tri"], 0) + 1
    if not dem:
        return None
    ma = max(dem, key=dem.get)
    return (ma, dem[ma]) if dem[ma] * 2 > sum(dem.values()) else None


def neu_dich_danh(than, dv):
    """Văn bản ghi rõ đơn vị ở phần Kính gửi hoặc sau chữ 'giao', 'đề nghị'."""
    t = bo_dau(than)
    ten = bo_dau(dv["ten"])
    kg = re.search(r"kinh gui(.{0,700}?)(can cu|thuc hien|nham |ngay \d)", t)
    if kg and ten in kg.group(1):
        return "Được ghi ở phần Kính gửi"
    if re.search(r"\b(giao|de nghi)\b.{0,45}" + re.escape(ten), t):
        return "Được giao đích danh trong nội dung"
    return ""


def tien_le_noi_gui(co_quan, lich_su):
    """Nơi gửi có ít nhất 3 văn bản bạn đã giao, 3/4 trong số đó cùng một đơn vị."""
    k = bo_dau(co_quan)
    if len(k) < 4:
        return None
    dem = {}
    for l in lich_su:
        if bo_dau(l.get("co_quan", "")) == k:
            dem[l["chu_tri"]] = dem.get(l["chu_tri"], 0) + 1
    n = sum(dem.values())
    if n < 3:
        return None
    ma = max(dem, key=dem.get)
    return (ma, dem[ma], n) if dem[ma] * 4 >= n * 3 else None


def de_xuat(trich_yeu, than, ky_hieu, don_vi, lich_su=(), don_thu=False, co_quan="", trong_tam=""):
    """trong_tam: tóm tắt và việc cần làm trích từ nội dung; từ khóa ở đây cho gần bằng điểm từ khóa trong trích yếu."""
    ty, th, tm = bo_dau(trich_yeu), bo_dau(than)[:12000], bo_dau(trong_tam)
    phan_kh = set(re.split(r"[-/]", ky_hieu.upper())) if ky_hieu else set()
    bang = []
    for dv in don_vi:
        diem, ly_do = 0.0, []
        for lv in dv["linh_vuc"]:
            tk = {bo_dau(t): t for t in lv["tu_khoa"]}
            trong_ty = [t for t in tk if _co(t, ty)]
            # bỏ từ khóa nằm gọn trong từ khóa dài hơn, tránh đếm hai lần
            trong_ty = [t for t in trong_ty if not any(t != k and t in k for k in trong_ty)]
            trong_tm = [t for t in tk if t not in trong_ty and _co(t, tm)]
            trong_tm = [t for t in trong_tm if not any(t != k and t in k for k in trong_tm)]
            trong_th = [t for t in tk if t not in trong_ty and t not in trong_tm and _co(t, th)]
            d = sum(3 + 0.5 * (len(t.split()) - 1) for t in trong_ty) + min(4.0, 2.0 * len(trong_tm)) + min(2.0, 0.5 * len(trong_th))
            if d:
                diem += d
                ly_do.append(dict(linh_vuc=lv["ten"], trich_yeu=[tk[t] for t in trong_ty], tom_tat=[tk[t] for t in trong_tm][:5], noi_dung=[tk[t] for t in trong_th][:5]))
        kh = [k for k in dv["ky_hieu"] if k.upper() in phan_kh]
        if kh:
            diem += 2
            ly_do.append(dict(linh_vuc="Nơi ban hành", trich_yeu=["ký hiệu " + kh[0]], noi_dung=[]))
        dd = neu_dich_danh(than, dv) if than else ""
        if dd:
            diem += 3
            ly_do.append(dict(linh_vuc="Nêu đích danh", trich_yeu=[dd], noi_dung=[]))
        if don_thu and dv.get("nhan_don_thu"):
            diem += 4
            ly_do.append(dict(linh_vuc="Đơn thư của công dân", trich_yeu=["Văn phòng tham mưu tiếp công dân, khiếu nại, tố cáo"], noi_dung=[]))
        if diem:
            bang.append(dict(ma=dv["ma"], diem=round(diem, 1), ly_do=ly_do, phoi_hop=bool(dv.get("chi_phoi_hop"))))
    tl = tien_le(trich_yeu, lich_su)
    if tl:
        dong = next((b for b in bang if b["ma"] == tl[0]), None)
        if not dong:
            dong = dict(ma=tl[0], diem=0, ly_do=[], phoi_hop=False)
            bang.append(dong)
        dong["diem"] += 4 + min(tl[1], 4)
        dong["phoi_hop"] = False
        dong["ly_do"].insert(0, dict(linh_vuc="Tiền lệ", trich_yeu=[f"{tl[1]} văn bản tương tự bạn đã giao đơn vị này"], noi_dung=[]))
    tn = tien_le_noi_gui(co_quan, lich_su)
    if tn:
        dong = next((b for b in bang if b["ma"] == tn[0]), None)
        if not dong:
            dong = dict(ma=tn[0], diem=0, ly_do=[], phoi_hop=False)
            bang.append(dong)
        dong["diem"] += 3 + (1 if tn[2] >= 6 else 0)  # một mình tín hiệu này chỉ đủ mức "cần xem"
        dong["phoi_hop"] = False
        dong["ly_do"].insert(0, dict(linh_vuc="Nơi gửi", trich_yeu=[f"{tn[1]}/{tn[2]} văn bản của {co_quan} bạn đã giao đơn vị này"], noi_dung=[]))
    bang.sort(key=lambda b: -b["diem"])
    chinh = [b for b in bang if not b["phoi_hop"]]
    if not chinh or chinh[0]["diem"] < 3:
        return dict(chu_tri="", phoi_hop=[], muc="thieu", bang=bang[:4])
    nhat = chinh[0]
    nhi = chinh[1]["diem"] if len(chinh) > 1 else 0
    ro = bool(trich_yeu) and not don_thu and nhat["diem"] >= 5 and nhat["diem"] >= 1.6 * nhi
    ph = [b["ma"] for b in bang if b is not nhat and b["diem"] >= 3 and
          (b["diem"] >= 0.4 * nhat["diem"] or any(l["linh_vuc"] == "Nêu đích danh" for l in b["ly_do"]))][:4]
    return dict(chu_tri=nhat["ma"], phoi_hop=ph, muc="ro" if ro else "xem", bang=bang[:4])


DON_THU = re.compile(r"\b(don khieu nai|don to cao|don phan anh|don kien nghi|don yeu cau|don xin|don thu|phieu chuyen don)\b")


def la_don_thu(trich_yeu, than):
    return bool(DON_THU.search(bo_dau(trich_yeu))) or bool(DON_THU.search(bo_dau(than[:600])))
