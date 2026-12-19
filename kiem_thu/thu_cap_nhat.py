"""Kiểm thử tự cập nhật trên bản sao chương trình và một 'GitHub giả' chạy trên máy. Không đụng GitHub thật,
không đụng thư mục chương trình thật."""
import functools
import hashlib
import http.client
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

sys.stdout.reconfigure(encoding="utf-8")
G = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="tlcv_cn_")
S = os.path.join(T, "github_gia")
os.environ["TLCV_NGUON_CAP_NHAT"] = ""  # đặt lại bên dưới khi đã có cổng
sys.path.insert(0, G)
import phat_hanh  # noqa: E402

loi = 0


def kt(ten, dk):
    global loi
    loi += not dk
    print("ĐẠT " if dk else "HỎNG", ten)


def chep_chuong_trinh(dich):
    for r in phat_hanh.danh_sach_tep(G):
        d = os.path.join(dich, *r.split("/"))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(os.path.join(G, *r.split("/")), d)
    phat_hanh.ghi_phien_ban(dich, "1.0.0")  # bài thử luôn coi bản sao là 1.0.0, không phụ thuộc phiên bản thật


def lam_phien_ban(v, sua=None):
    """Tạo thư mục S/v<v> (bản sao chương trình đổi số phiên bản) và đặt bản kê của nó làm bản mới nhất."""
    d = os.path.join(S, "v" + v)
    shutil.rmtree(d, ignore_errors=True)
    chep_chuong_trinh(d)
    phat_hanh.ghi_phien_ban(d, v)
    if sua:
        sua(d)
    bk = phat_hanh.tao_ban_ke(d, v, f"Bản thử {v}")
    os.makedirs(os.path.join(S, "main"), exist_ok=True)
    shutil.copy2(os.path.join(d, "cap_nhat.json"), os.path.join(S, "main", "cap_nhat.json"))
    return bk


def bam(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def anh_chup(goc):
    return {r: bam(os.path.join(goc, *r.split("/"))) for r in phat_hanh.danh_sach_tep(goc)}


# GitHub giả
os.makedirs(S)
may = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=S))
http.server.SimpleHTTPRequestHandler.log_message = lambda *a, **k: None  # không in nhật ký truy cập
threading.Thread(target=may.serve_forever, daemon=True).start()
NGUON = f"http://127.0.0.1:{may.server_address[1]}"
os.environ["TLCV_NGUON_CAP_NHAT"] = NGUON
import phien_ban  # noqa: E402
phien_ban.PHIEN_BAN = "1.0.0"  # trước khi nạp cap_nhat, để so phiên bản như bản sao 1.0.0
import cap_nhat  # noqa: E402  (đọc NGUON lúc nạp)

CONG = 8797
srv = None
try:
    # ---------- phần lõi ----------
    P = os.path.join(T, "chuong_trinh")
    chep_chuong_trinh(P)
    phat_hanh.tao_ban_ke(P, "1.0.0", "Bản đầu")
    goc0 = anh_chup(P)
    kt("chưa có bản mới: báo đang dùng bản mới nhất", (lam_phien_ban("1.0.0"), not cap_nhat.kiem_tra()["co_moi"])[1])
    bk = lam_phien_ban("1.0.1", lambda d: open(os.path.join(d, "giao_dien.html"), "a", encoding="utf-8").write("<!-- BAN 1.0.1 -->"))
    k = cap_nhat.kiem_tra()
    kt("có bản mới 1.0.1", k["co_moi"] and k["moi"] == "1.0.1")
    with open(os.path.join(S, "v1.0.1", "giao_dien.html"), "a", encoding="utf-8") as f:
        f.write("<!-- bị sửa trên đường -->")
    try:
        cap_nhat.ap_dung(P, k["ban_ke"]); ok = False
    except cap_nhat.LoiCapNhat as e:
        ok = "không khớp mã kiểm tra" in str(e)
    kt("tệp bị sửa: từ chối, không đổi gì", ok and anh_chup(P) == goc0 and not os.path.exists(os.path.join(P, "_cap_nhat_tam")))
    bk = lam_phien_ban("1.0.1", lambda d: open(os.path.join(d, "giao_dien.html"), "a", encoding="utf-8").write("<!-- BAN 1.0.1 -->"))
    for xau in ({"../ngoai.py": "0" * 64}, {"du_lieu/phuong/cong_van.db": "0" * 64}, {"C:/Windows/x.py": "0" * 64}):
        try:
            cap_nhat.ap_dung(P, dict(bk, tep={**bk["tep"], **xau})); ok = False
        except cap_nhat.LoiCapNhat:
            ok = True
        kt(f"bản kê có đường dẫn nguy hiểm {list(xau)[0]}: từ chối", ok and anh_chup(P) == goc0)

    def loi_cu_phap(d):
        with open(os.path.join(d, "xu_ly.py"), "a", encoding="utf-8") as f:
            f.write("\ndef hong(:\n")
    lam_phien_ban("1.0.9", loi_cu_phap)
    try:
        cap_nhat.ap_dung(P, cap_nhat.kiem_tra()["ban_ke"]); ok = False
    except cap_nhat.LoiCapNhat as e:
        ok = "bị lỗi" in str(e)
    kt("tệp .py lỗi cú pháp: từ chối, không đổi gì", ok and anh_chup(P) == goc0)
    shutil.rmtree(os.path.join(S, "v1.0.9"))
    bk = lam_phien_ban("1.0.1", lambda d: open(os.path.join(d, "giao_dien.html"), "a", encoding="utf-8").write("<!-- BAN 1.0.1 -->"))
    cap_nhat.ap_dung(P, cap_nhat.kiem_tra()["ban_ke"])
    kt("cập nhật: đúng tệp mới, có bản sao lưu", 'PHIEN_BAN = "1.0.1"' in open(os.path.join(P, "phien_ban.py"), encoding="utf-8").read()
       and "BAN 1.0.1" in open(os.path.join(P, "giao_dien.html"), encoding="utf-8").read() and cap_nhat.co_ban_truoc(P))
    os.makedirs(os.path.join(P, "du_lieu", "phuong"), exist_ok=True)
    open(os.path.join(P, "du_lieu", "phuong", "cong_van.db"), "w").write("du lieu that")
    kt("quay lại: đúng bản cũ, dữ liệu không bị đụng", cap_nhat.quay_lai(P) == "1.0.0" and anh_chup(P) == goc0 and not cap_nhat.co_ban_truoc(P)
       and open(os.path.join(P, "du_lieu", "phuong", "cong_van.db")).read() == "du lieu that")

    # ---------- qua máy chủ: cập nhật, tự khởi động lại, quay lại, canh chừng ----------
    shutil.rmtree(P)
    chep_chuong_trinh(P)
    phat_hanh.tao_ban_ke(P, "1.0.0", "Bản đầu")
    shutil.copy2(os.path.join(G, "cau_hinh", "don_vi_phuong.json"), os.path.join(T, "dv.json"))
    json.dump({"ho_so": "phuong"}, open(os.path.join(T, "tl.json"), "w"))
    env = {**os.environ, "TLCV_DU_LIEU": os.path.join(T, "dl"), "TLCV_CAU_HINH": os.path.join(T, "dv.json"), "TLCV_THIET_LAP": os.path.join(T, "tl.json"),
           "TLCV_CONG": str(CONG), "PYTHONUTF8": "1", "TLCV_TAI_KHOAN": os.path.join(T, "tk_thu.json")}
    srv = subprocess.Popen([sys.executable, os.path.join(P, "may_chu.py"), "--khong-mo"], cwd=P, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def goi(m, d, b=None, h=None):
        c = http.client.HTTPConnection("127.0.0.1", CONG, timeout=30)
        c.request(m, d, b, {"Host": f"127.0.0.1:{CONG}", **(h or {})})
        r = c.getresponse()
        return r.status, r.read()

    # ---- đăng nhập phần mềm (từ 1.8.0): tài khoản thử trong thư mục tạm, mọi lời gọi có khóa phiên đều kèm phiên đăng nhập ----
    import dang_nhap as _dn
    MK_THU = "Thu-kiem-9x7q"
    TAI_KHOAN_THU = os.path.join(T, "tk_thu.json")
    _dn.TaiKhoan(TAI_KHOAN_THU, os.path.join(T, "phien_bo.json")).ghi("admin", MK_THU)
    CK = {"v": ""}
    _goi_tho = goi


    def dang_nhap_thu(k_):
        c = http.client.HTTPConnection("127.0.0.1", CONG, timeout=30)
        c.request("POST", "/api/dang-nhap", json.dumps({"ten": "admin", "mat_khau": MK_THU}).encode(), {"Host": f"127.0.0.1:{CONG}", "X-Khoa": k_})
        r = c.getresponse()
        r.read()
        CK["v"] = (r.getheader("Set-Cookie") or "").split(";")[0]


    def goi(m, d, b=None, h=None):  # noqa: F811
        h = dict(h or {})
        if "X-Khoa" in h:
            if not CK["v"]:
                dang_nhap_thu(h["X-Khoa"])
            h["Cookie"] = CK["v"]
        s_, b_ = _goi_tho(m, d, b, h)
        if s_ == 401 and "X-Khoa" in h:
            dang_nhap_thu(h["X-Khoa"])
            h["Cookie"] = CK["v"]
            s_, b_ = _goi_tho(m, d, b, h)
        return s_, b_

    def khoa(giay=90):
        for _ in range(giay * 4):
            try:
                s_, b_ = goi("GET", "/")
                if s_ == 200:
                    return re.search(r'KHOA="([^"]+)"', b_.decode()).group(1)
            except OSError:
                pass
            time.sleep(0.25)

    def cn(k_, hd=None):
        if hd:
            return goi("POST", "/api/cap-nhat", json.dumps({"hanh_dong": hd}).encode(), {"X-Khoa": k_})
        return json.loads(goi("GET", "/api/cap-nhat", h={"X-Khoa": k_})[1])

    def cho_doi_ban(k_cu, giay=90):
        """Đợi máy chủ mới (khóa khác khóa cũ) chạy lên."""
        t0 = time.time()
        while time.time() - t0 < giay:
            k_ = khoa(2)
            if k_ and k_ != k_cu:
                return k_
            time.sleep(0.5)

    K = khoa()
    kt("máy chủ bản 1.0.0 chạy", K and cn(K)["phien_ban"] == "1.0.0")
    s_, b_ = cn(K, "kiem_tra")
    kt("máy chủ thấy bản mới 1.0.1", s_ == 200 and json.loads(b_)["co_moi"] and json.loads(b_)["moi"] == "1.0.1")
    s_, _ = cn(K, "ap_dung")
    K2 = cho_doi_ban(K)
    kt("phiên đăng nhập còn hiệu lực sau khi tự cập nhật, khởi động lại", bool(K2) and _goi_tho("GET", "/api/cap-nhat", h={"X-Khoa": K2, "Cookie": CK["v"]})[0] == 200)
    kt("bấm Cập nhật: tự khởi động lại, lên bản 1.0.1", s_ == 200 and K2 and cn(K2)["phien_ban"] == "1.0.1" and cn(K2)["co_ban_truoc"])
    cn(K2, "quay_lai")
    K3 = cho_doi_ban(K2)
    kt("bấm Quay lại: về bản 1.0.0", K3 and cn(K3)["phien_ban"] == "1.0.0" and not cn(K3)["co_ban_truoc"])

    def hong_khi_chay(d):
        p = os.path.join(d, "may_chu.py")
        n = open(p, encoding="utf-8").read()
        open(p, "w", encoding="utf-8").write("raise SystemExit(3)  # bản hỏng để thử canh chừng\n" + n)
    lam_phien_ban("1.0.2", hong_khi_chay)
    s_, _ = cn(K3, "ap_dung")
    print("   (đợi tiến trình canh chừng, tối đa khoảng 70 giây)")
    K4 = cho_doi_ban(K3, 120)
    t = cn(K4) if K4 else {}
    if not (t.get("phien_ban") == "1.0.0" and "khôi phục" in t.get("loi_lan_truoc", "")):
        print("   chẩn đoán: K4 =", bool(K4), "| trả về:", {k: t.get(k) for k in ("phien_ban", "loi_lan_truoc", "co_ban_truoc")})
        print("   phien_ban.py:", open(os.path.join(P, "phien_ban.py"), encoding="utf-8").read().strip(),
              "| có _ban_truoc:", os.path.isdir(os.path.join(P, "_ban_truoc")), "| có _cap_nhat_loi.txt:", os.path.exists(os.path.join(P, "_cap_nhat_loi.txt")),
              "| có tệp canh chừng:", os.path.exists(os.path.join(P, "du_lieu", "_giam_sat.py")), "| dòng đầu may_chu.py:", open(os.path.join(P, "may_chu.py"), encoding="utf-8").readline().strip()[:60])
    kt("bản mới không chạy được: canh chừng tự khôi phục bản 1.0.0 và báo lỗi", s_ == 200 and t.get("phien_ban") == "1.0.0" and "khôi phục" in t.get("loi_lan_truoc", ""))
finally:
    import socket
    r = subprocess.run(["netstat", "-ano"], capture_output=True, text=True)
    for dong in r.stdout.splitlines():
        if f"127.0.0.1:{CONG} " in dong and "LISTENING" in dong:
            subprocess.run(["taskkill", "/F", "/PID", dong.split()[-1]], capture_output=True)
    if srv:
        srv.kill()
    may.shutdown()
    time.sleep(0.5)
    shutil.rmtree(T, ignore_errors=True)
print("Số mục hỏng:", loi)
sys.exit(bool(loi))
