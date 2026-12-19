"""Tài khoản đăng nhập phần mềm và phiên đăng nhập. Chỉ lưu trên máy, không gửi đi đâu.

- Mật khẩu lưu dạng băm PBKDF2-SHA256 có muối; mã nguồn không chứa mật khẩu.
- Chưa có tệp tai_khoan.json thì dùng tài khoản mặc định (admin). Đổi mật khẩu trong mục Đơn vị và cài đặt.
- Quên mật khẩu: xóa tệp du_lieu/cau_hinh/tai_khoan.json, phần mềm quay về mật khẩu mặc định.
- Phiên đăng nhập kéo dài 12 giờ kể từ lúc đăng nhập; lưu mã băm của phiên trong du_lieu/phien.json
  để khởi động lại (sau cập nhật) không phải đăng nhập lại.
"""
import hashlib
import json
import os
import secrets
import threading
import time

TEN_MAC_DINH = "admin"
MAC_DINH = dict(ten=TEN_MAC_DINH, muoi="c1b5caf7a369619a69a6d3e6aadbdb45",
                bam="110a273fddee1119f6825b61066d1f9bc21ad77d93e3506872e1350f260714b2", vong=310000, mac_dinh=True)
VONG = 310000
THOI_HAN = 12 * 3600
_khoa = threading.Lock()


class LoiDangNhap(Exception):
    pass


def _bam(mk, muoi, vong):
    return hashlib.pbkdf2_hmac("sha256", mk.encode("utf-8"), bytes.fromhex(muoi), vong).hex()


class TaiKhoan:
    def __init__(self, tep_tai_khoan, tep_phien):
        self.tep, self.tep_phien = tep_tai_khoan, tep_phien
        self.sai, self.khoa_den = 0, 0.0
        self.phien = self._doc_phien()

    # ---- tài khoản ----
    def doc(self):
        try:
            with open(self.tep, encoding="utf-8") as f:
                t = json.load(f)
            if all(isinstance(t.get(k), str) and t[k] for k in ("ten", "muoi", "bam")) and int(t.get("vong", 0)) >= 100000:
                return t
        except (OSError, ValueError, TypeError):
            pass
        return dict(MAC_DINH)

    def ghi(self, ten, mk):
        muoi = secrets.token_hex(16)
        t = dict(ten=ten, muoi=muoi, bam=_bam(mk, muoi, VONG), vong=VONG, mac_dinh=False, doi_luc=time.strftime("%Y-%m-%dT%H:%M:%S"))
        os.makedirs(os.path.dirname(self.tep), exist_ok=True)
        tam = self.tep + ".tam"
        with open(tam, "w", encoding="utf-8") as f:
            json.dump(t, f, ensure_ascii=False, indent=1)
        os.replace(tam, self.tep)

    def dung(self, ten, mk):
        t = self.doc()
        dung_ten = secrets.compare_digest(str(ten).strip().lower().encode(), t["ten"].lower().encode())
        dung_mk = secrets.compare_digest(_bam(str(mk), t["muoi"], int(t["vong"])), t["bam"])
        return dung_ten and dung_mk

    def dang_nhap(self, ten, mk):
        """Trả về mã phiên. Sai 5 lần liền thì khóa 30 giây, mỗi lần sai thêm sau đó khóa lâu gấp đôi (tối đa 15 phút)."""
        with _khoa:
            con = self.khoa_den - time.time()
            if con > 0:
                raise LoiDangNhap(f"Nhập sai nhiều lần. Thử lại sau {int(con) + 1} giây.")
        if not self.dung(ten, mk):
            with _khoa:
                self.sai += 1
                if self.sai >= 5:
                    self.khoa_den = time.time() + min(900, 30 * 2 ** (self.sai - 5))
            raise LoiDangNhap("Tên đăng nhập hoặc mật khẩu không đúng.")
        with _khoa:
            self.sai, self.khoa_den = 0, 0.0
        return self.tao_phien()

    def doi_mat_khau(self, cu, moi, giu_phien=None):
        if not self.dung(self.doc()["ten"], cu):
            raise LoiDangNhap("Mật khẩu hiện tại không đúng.")
        moi = str(moi)
        if len(moi) < 8 or not any(c.isalpha() for c in moi) or not any(c.isdigit() for c in moi):
            raise LoiDangNhap("Mật khẩu mới cần ít nhất 8 ký tự, có cả chữ và số.")
        if moi == cu:
            raise LoiDangNhap("Mật khẩu mới phải khác mật khẩu hiện tại.")
        self.ghi(self.doc()["ten"], moi)
        with _khoa:  # đăng xuất mọi phiên khác
            giu = hashlib.sha256(giu_phien.encode()).hexdigest() if giu_phien else None
            self.phien = {k: v for k, v in self.phien.items() if k == giu}
            self._ghi_phien()

    def thong_tin(self):
        t = self.doc()
        return dict(ten=t["ten"], mac_dinh=bool(t.get("mac_dinh")), doi_luc=t.get("doi_luc", ""))

    # ---- phiên ----
    def _doc_phien(self):
        try:
            with open(self.tep_phien, encoding="utf-8") as f:
                p = json.load(f)
            bay_gio = time.time()
            return {k: float(v) for k, v in p.items() if isinstance(k, str) and len(k) == 64 and float(v) > bay_gio}
        except (OSError, ValueError, TypeError, AttributeError):
            return {}

    def _ghi_phien(self):
        try:
            os.makedirs(os.path.dirname(self.tep_phien), exist_ok=True)
            tam = self.tep_phien + ".tam"
            with open(tam, "w", encoding="utf-8") as f:
                json.dump(self.phien, f)
            os.replace(tam, self.tep_phien)
        except OSError:
            pass

    def tao_phien(self):
        ma = secrets.token_urlsafe(32)
        with _khoa:
            bay_gio = time.time()
            self.phien = {k: v for k, v in self.phien.items() if v > bay_gio}
            self.phien[hashlib.sha256(ma.encode()).hexdigest()] = bay_gio + THOI_HAN
            self._ghi_phien()
        return ma

    def con_han(self, ma):
        if not ma:
            return False
        h = hashlib.sha256(ma.encode()).hexdigest()
        with _khoa:
            het = self.phien.get(h)
            if het and het > time.time():
                return True
            if het:
                del self.phien[h]
                self._ghi_phien()
        return False

    def huy(self, ma):
        if not ma:
            return
        with _khoa:
            if self.phien.pop(hashlib.sha256(ma.encode()).hexdigest(), None):
                self._ghi_phien()
