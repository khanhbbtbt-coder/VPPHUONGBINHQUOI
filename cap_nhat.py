"""Cập nhật phiên bản mới từ kho GitHub của công cụ.

- Chỉ ĐỌC tệp công khai trên GitHub (bản kê cap_nhat.json và các tệp chương trình của phiên bản mới).
  Không gửi dữ liệu, công văn hay cấu hình nào của bạn đi đâu.
- Chỉ tải các tệp có tên trong bản kê, đúng loại tệp chương trình, không bao giờ đụng thư mục du_lieu.
- Mỗi tệp phải khớp mã SHA-256 ghi trong bản kê; sai một tệp là không cập nhật gì.
- Giữ bản đang dùng trong _ban_truoc/ để quay lại khi cần.
"""
import hashlib
import json
import os
import re
import shutil
import urllib.error
import urllib.request

from phien_ban import PHIEN_BAN

NGUON = os.environ.get("TLCV_NGUON_CAP_NHAT") or "https://raw.githubusercontent.com/khanhbbtbt-coder/VPPHUONGBINHQUOI"
BAN_KE = "cap_nhat.json"
DUOI_HOP_LE = {".py", ".html", ".json", ".b64", ".md", ".txt", ".bat"}
THU_MUC_CAM = {"du_lieu", "_ban_truoc", "_cap_nhat_tam", ".git", "kiem_thu"}
TOI_DA_TEP = 20 * 1024 * 1024


class LoiCapNhat(Exception):
    pass


def so(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3]) or (0,)


def _tai(url):
    req = urllib.request.Request(url, headers={"User-Agent": "TroLyPhanCongVan/" + PHIEN_BAN, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = r.read(TOI_DA_TEP + 1)
    if len(d) > TOI_DA_TEP:
        raise LoiCapNhat("Tệp tải về quá lớn, không cập nhật.")
    return d


def hop_le(duong):
    """Đường dẫn tương đối, không thoát ra ngoài thư mục chương trình, không vào thư mục dữ liệu, đúng loại tệp."""
    if not isinstance(duong, str) or not duong or duong.startswith(("/", "\\")) or ":" in duong:
        return False
    phan = duong.replace("\\", "/").split("/")
    if any(p in ("", ".", "..") for p in phan) or phan[0] in THU_MUC_CAM:
        return False
    return os.path.splitext(duong)[1].lower() in DUOI_HOP_LE and duong != BAN_KE


def _duong(goc, p):
    return os.path.join(goc, *p.split("/"))


def doc_ban_ke(goc):
    try:
        with open(os.path.join(goc, BAN_KE), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"phien_ban": PHIEN_BAN, "tep": {}}


def kiem_tra():
    try:
        bk = json.loads(_tai(f"{NGUON}/main/{BAN_KE}"))
    except LoiCapNhat:
        raise
    except urllib.error.HTTPError as e:
        raise LoiCapNhat("Trên GitHub chưa có bản phát hành nào." if e.code == 404 else f"GitHub trả lỗi {e.code} khi kiểm tra phiên bản.")
    except Exception:
        raise LoiCapNhat("Không kết nối được GitHub để kiểm tra phiên bản mới.")
    moi = str(bk.get("phien_ban", ""))
    if not re.fullmatch(r"\d+\.\d+\.\d+", moi):
        raise LoiCapNhat("Bản kê phiên bản trên GitHub không hợp lệ.")
    return dict(phien_ban=PHIEN_BAN, moi=moi, co_moi=so(moi) > so(PHIEN_BAN), ngay=str(bk.get("ngay", ""))[:20],
                ghi_chu=str(bk.get("ghi_chu", ""))[:2000], ban_cai_toi_thieu=str(bk.get("ban_cai_toi_thieu", "")), ban_ke=bk)


def ap_dung(goc, bk):
    """Tải, kiểm tra, sao lưu bản đang dùng rồi thay tệp. Lỗi giữa chừng thì tự quay lại."""
    moi, tep = str(bk.get("phien_ban", "")), bk.get("tep") or {}
    if not tep or not all(hop_le(p) and re.fullmatch(r"[0-9a-f]{64}", str(h)) for p, h in tep.items()):
        raise LoiCapNhat("Bản kê có tệp không hợp lệ, không cập nhật.")
    if not {"may_chu.py", "phien_ban.py"} <= set(tep):
        raise LoiCapNhat("Bản kê thiếu tệp chính, không cập nhật.")
    tam = os.path.join(goc, "_cap_nhat_tam")
    shutil.rmtree(tam, ignore_errors=True)
    os.makedirs(tam)
    try:
        for p, h in tep.items():
            try:
                d = _tai(f"{NGUON}/v{moi}/{p}")
            except LoiCapNhat:
                raise
            except Exception:
                raise LoiCapNhat(f"Không tải được tệp {p} của phiên bản {moi}.")
            if hashlib.sha256(d).hexdigest() != h:
                raise LoiCapNhat(f"Tệp {p} tải về không khớp mã kiểm tra, không cập nhật.")
            dich = _duong(tam, p)
            os.makedirs(os.path.dirname(dich), exist_ok=True)
            with open(dich, "wb") as f:
                f.write(d)
        for p in tep:  # tệp .py lỗi cú pháp thì không cập nhật
            if p.endswith(".py"):
                try:
                    with open(_duong(tam, p), encoding="utf-8") as f:
                        compile(f.read(), p, "exec")
                except (SyntaxError, UnicodeDecodeError, ValueError):
                    raise LoiCapNhat(f"Tệp {p} của phiên bản {moi} bị lỗi, không cập nhật.")
    except Exception:
        shutil.rmtree(tam, ignore_errors=True)
        raise
    cu = doc_ban_ke(goc)
    bt = os.path.join(goc, "_ban_truoc")
    shutil.rmtree(bt, ignore_errors=True)
    os.makedirs(bt)
    for p in set(cu.get("tep") or {}) | set(tep):
        if hop_le(p) and os.path.exists(_duong(goc, p)):
            dich = _duong(bt, p)
            os.makedirs(os.path.dirname(dich), exist_ok=True)
            shutil.copy2(_duong(goc, p), dich)
    with open(os.path.join(bt, BAN_KE), "w", encoding="utf-8") as f:
        json.dump(cu, f, ensure_ascii=False, indent=1)
    try:
        for p in tep:
            dich = _duong(goc, p)
            os.makedirs(os.path.dirname(dich), exist_ok=True)
            os.replace(_duong(tam, p), dich)
        for p in set(cu.get("tep") or {}) - set(tep):
            if hop_le(p) and os.path.exists(_duong(goc, p)):
                os.remove(_duong(goc, p))
        with open(os.path.join(goc, BAN_KE), "w", encoding="utf-8") as f:
            json.dump(bk, f, ensure_ascii=False, indent=1)
    except Exception:
        quay_lai(goc)
        raise LoiCapNhat("Lỗi khi thay tệp; đã quay lại phiên bản trước.")
    finally:
        shutil.rmtree(tam, ignore_errors=True)
    return moi


def co_ban_truoc(goc):
    return os.path.exists(os.path.join(goc, "_ban_truoc", BAN_KE))


def quay_lai(goc):
    """Khôi phục phiên bản trước từ _ban_truoc/."""
    bt = os.path.join(goc, "_ban_truoc")
    if not co_ban_truoc(goc):
        raise LoiCapNhat("Không có phiên bản trước để quay lại.")
    with open(os.path.join(bt, BAN_KE), encoding="utf-8") as f:
        truoc = json.load(f)
    hien = doc_ban_ke(goc)
    for p in set(hien.get("tep") or {}) - set(truoc.get("tep") or {}):
        if hop_le(p) and os.path.exists(_duong(goc, p)):
            os.remove(_duong(goc, p))  # tệp chỉ có ở bản mới
    for goc_con, _, cac_tep in os.walk(bt):
        for t in cac_tep:
            nguon = os.path.join(goc_con, t)
            p = os.path.relpath(nguon, bt).replace("\\", "/")
            if p == BAN_KE or hop_le(p):
                dich = _duong(goc, p)
                os.makedirs(os.path.dirname(dich), exist_ok=True)
                shutil.copy2(nguon, dich)
    shutil.rmtree(bt, ignore_errors=True)
    return truoc.get("phien_ban", "")
