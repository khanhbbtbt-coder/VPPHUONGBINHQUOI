"""Kiểm thử bộ cài đã đóng gói: cài vào thư mục tạm (không lối tắt, không ghi Windows), chạy bản đã cài,
thử đọc tệp, xuất Excel, tự lấy từ trang giả, tự cập nhật lên bản giả rồi quay lại, gỡ cài đặt."""
import functools, glob, hashlib, http.client, http.server, io, json, os, re, shutil, subprocess, sys, tempfile, threading, time

sys.stdout.reconfigure(encoding="utf-8")
DG = os.path.dirname(os.path.abspath(__file__))
G = os.path.dirname(DG)
sys.path.insert(0, G)
import phat_hanh  # noqa: E402
from phien_ban import PHIEN_BAN as V0  # noqa: E402
V1 = ".".join(V0.split(".")[:2] + [str(int(V0.split(".")[2]) + 1)])  # bản giả kế tiếp

BO_CAI = sorted(glob.glob(os.path.join(DG, "ket_qua", "TroLyCongVan-CaiDat-*.exe")))[-1]
T = tempfile.mkdtemp(prefix="tlcv_bc_")
CONG = 8796
loi = 0


def kt(ten, dk):
    global loi
    loi += not dk
    print("ĐẠT " if dk else "HỎNG", ten)


def cai(thu_muc, them=()):
    return subprocess.run([BO_CAI, "--tu-dong", "--kiem-thu", "--thu-muc", thu_muc, *them], timeout=300).returncode


def goi(m, d, b=None, h=None):
    c = http.client.HTTPConnection("127.0.0.1", CONG, timeout=30)
    c.request(m, d, b, {"Host": f"127.0.0.1:{CONG}", **(h or {})})
    r = c.getresponse()
    return r.status, r.read()


# ---- đăng nhập phần mềm (từ 1.8.0): tài khoản thử trong thư mục tạm, mọi lời gọi có khóa phiên đều kèm phiên đăng nhập ----
import dang_nhap as _dn  # noqa: E402
MK_THU = "Thu-kiem-9x7q"
TAI_KHOAN_THU = os.path.join(T, "tk_thu.json")
_dn.TaiKhoan(TAI_KHOAN_THU, os.path.join(T, "phien_bo.json")).ghi("admin", MK_THU)
os.environ["TLCV_TAI_KHOAN"] = TAI_KHOAN_THU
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


def khoa(giay=60, khac=None):
    t0 = time.time()
    while time.time() - t0 < giay:
        try:
            s, b = goi("GET", "/")
            if s == 200:
                k = re.search(r'KHOA="([^"]+)"', b.decode()).group(1)
                if k != khac:
                    return k
        except OSError:
            pass
        time.sleep(0.3)


def tat_may_chu():
    r = subprocess.run(["netstat", "-ano"], capture_output=True, text=True)
    for d in r.stdout.splitlines():
        if f"127.0.0.1:{CONG} " in d and "LISTENING" in d:
            subprocess.run(["taskkill", "/F", "/PID", d.split()[-1]], capture_output=True)


S = os.path.join(T, "github_gia")
os.makedirs(S)
http.server.SimpleHTTPRequestHandler.log_message = lambda *a, **k: None
gh = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=S))
threading.Thread(target=gh.serve_forever, daemon=True).start()
srv = None
try:
    P = os.path.join(T, "Programs", "TroLyPhanCongVan")
    t0 = time.time()
    LT = os.path.join(T, "loi_tat")
    ma = cai(P, ["--thu-loi-tat", LT])
    kt(f"bộ cài chạy xong ({time.time() - t0:.0f} giây)", ma == 0 and os.path.exists(os.path.join(P, "TroLyPhanCongVan.exe")))
    kt("có Python đóng gói, mã công cụ cạnh .exe, ghi phiên bản bộ cài",
       os.path.isdir(os.path.join(P, "_internal")) and os.path.exists(os.path.join(P, "may_chu.py")) and open(os.path.join(P, "ban_cai_dat.txt")).read().strip() == V0)
    lnk = os.path.join(LT, "Trợ lý công văn.lnk")
    ok_lt = os.path.exists(lnk)
    if ok_lt:
        import win32com.client
        tam = os.path.join(T, "kt.lnk"); shutil.copy2(lnk, tam)  # WshShortcut không đọc được tên có dấu
        sc = win32com.client.Dispatch("WScript.Shell").CreateShortcut(tam)
        ok_lt = os.path.normcase(sc.TargetPath) == os.path.normcase(os.path.join(P, "TroLyPhanCongVan.exe")) and sc.WindowStyle == 7
    tess = os.path.join(P, "tesseract", "tesseract.exe")
    ok_ocr = False
    if os.path.exists(tess):
        from PIL import Image, ImageDraw, ImageFont
        im = Image.new("L", (1400, 240), 255)
        ImageDraw.Draw(im).text((40, 70), "PHƯỜNG BÌNH QUỚI đề nghị báo cáo", font=ImageFont.truetype(r"C:\Windows\Fonts\times.ttf", 44), fill=0)
        im.save(os.path.join(T, "ocr.png"))
        r_ = subprocess.run([tess, os.path.join(T, "ocr.png"), "-", "-l", "vie"], capture_output=True, timeout=60,
                            env={"SystemRoot": os.environ["SystemRoot"], "PATH": r"C:\Windows\System32", "TESSDATA_PREFIX": os.path.join(P, "tesseract", "tessdata")})
        ok_ocr = r_.returncode == 0 and "BÌNH QUỚI" in r_.stdout.decode("utf-8", "ignore")
    kt("Tesseract đi kèm chạy độc lập, nhận đúng chữ tiếng Việt", ok_ocr)
    kt("bộ cài tạo được lối tắt (tên có dấu), trỏ đúng tệp .exe", ok_lt)
    import winreg
    try:
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\TroLyPhanCongVan-KiemThu\Uninstall")
        ok_dk = winreg.QueryValueEx(k, "DisplayName")[0] == "Trợ lý công văn" and "--go-cai-dat" in winreg.QueryValueEx(k, "UninstallString")[0]
        winreg.CloseKey(k)
    except OSError:
        ok_dk = False
    for kh in (r"Software\TroLyPhanCongVan-KiemThu\Uninstall", r"Software\TroLyPhanCongVan-KiemThu"):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, kh)
        except OSError:
            pass
    kt("bộ cài ghi được mục gỡ cài đặt (khóa thử, đã xóa)", ok_dk)
    # trang giả, tệp thử
    dl = os.path.join(T, "du_lieu_nguoi_dung")
    shutil.copy2(os.path.join(G, "cau_hinh", "don_vi_phuong.json"), os.path.join(T, "dv.json"))
    json.dump({"ho_so": "phuong"}, open(os.path.join(T, "tl.json"), "w"))
    open(os.path.join(T, "gia.html"), "w", encoding="utf-8").write('<a>Văn bản đến chờ xử lý (1)</a><table><tr><th>Số ký hiệu</th><th>Đơn vị ban hành</th><th>Trích yếu</th><th>Hạn xử lý</th></tr>'
                                                                  '<tr><td>9/SNV-TĐKT</td><td>Sở Nội vụ</td><td>Về việc xét khen thưởng năm 2026</td><td>30/12/2026</td></tr></table>')
    env = {**os.environ, "TLCV_DU_LIEU": os.path.join(T, "dl_ho_so"), "TLCV_CAU_HINH": os.path.join(T, "dv.json"), "TLCV_THIET_LAP": os.path.join(T, "tl.json"),
           "TLCV_GOC_DU_LIEU": dl, "TLCV_CONG": str(CONG), "TLCV_HTML_GIA": os.path.join(T, "gia.html"), "TLCV_NGUON_CAP_NHAT": f"http://127.0.0.1:{gh.server_address[1]}"}
    srv = subprocess.Popen([os.path.join(P, "TroLyPhanCongVan.exe"), "--khong-mo"], cwd=P, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=0x08000000)
    K = khoa(90)
    kt("bản đã cài khởi động, phục vụ giao diện", bool(K))
    if not K:
        print(srv.stderr.read().decode("utf-8", "replace")[-3000:])
        raise SystemExit
    H = {"X-Khoa": K}
    J = lambda d: json.loads(goi("GET", d, h=H)[1])
    kt(f"đúng phiên bản {V0}", J("/api/thiet-lap")["phien_ban"] == V0)
    import docx, pymupdf
    d = docx.Document(); [d.add_paragraph(x) for x in ("SỞ XÂY DỰNG", "Số: 77/SXD-TTr", "V/v tăng cường quản lý trật tự xây dựng", "Thành phố Hồ Chí Minh, ngày 10 tháng 12 năm 2026", "Kính gửi: các phường.", "Đề nghị báo cáo trước ngày 25/12/2026.")]
    b = io.BytesIO(); d.save(b)
    s, r = goi("POST", "/api/tep", b.getvalue(), {**H, "X-Ten-Tep": "thu.docx"})
    kt("đọc DOCX bằng thư viện đóng gói", s == 200 and "id" in json.loads(r))
    pdf = pymupdf.open(); pg = pdf.new_page(); pg.insert_text((72, 72), "SO TAI CHINH\nSo: 12/STC-NS\nV/v lap du toan ngan sach nam 2027\nKinh gui: cac phuong.", fontsize=11)
    s, r = goi("POST", "/api/tep", pdf.tobytes(), {**H, "X-Ten-Tep": "thu.pdf"})
    kt("đọc PDF bằng thư viện đóng gói", s == 200 and "id" in json.loads(r))
    goi("POST", "/api/keo", b"{}", H)
    for _ in range(60):
        k = J("/api/keo")
        if k["lan"] >= 1 and not k["dang_chay"]:
            break
        time.sleep(0.3)
    kt("tự lấy từ trang danh sách giả", k["loai"] == "ok" and k["moi"] == 1)
    ds = J("/api/ds")["ds"]
    goi("POST", "/api/duyet", json.dumps({"ds": [{"id": ds[0]["id"], "chu_tri": "VHXH"}]}).encode(), H)
    s, x = goi("GET", "/api/xuat", h=H)
    kt("xuất Excel bằng thư viện đóng gói", s == 200 and x[:2] == b"PK")
    # tự cập nhật trên bản đã cài: bản giả 1.1.1 chép từ chính bản đã cài
    v = os.path.join(S, "v" + V1)
    for rr in phat_hanh.danh_sach_tep(P):
        dd = os.path.join(v, *rr.split("/")); os.makedirs(os.path.dirname(dd), exist_ok=True); shutil.copy2(os.path.join(P, *rr.split("/")), dd)
    phat_hanh.ghi_phien_ban(v, V1)
    phat_hanh.tao_ban_ke(v, V1, "Bản thử trên bản cài")
    os.makedirs(os.path.join(S, "main")); shutil.copy2(os.path.join(v, "cap_nhat.json"), os.path.join(S, "main", "cap_nhat.json"))
    s, b2 = goi("POST", "/api/cap-nhat", json.dumps({"hanh_dong": "ap_dung"}).encode(), H)
    K2 = khoa(90, K)
    kt(f"bản đã cài tự cập nhật lên {V1} và tự khởi động lại", s == 200 and K2 and json.loads(goi("GET", "/api/thiet-lap", h={"X-Khoa": K2})[1])["phien_ban"] == V1)
    kt("phiên đăng nhập còn hiệu lực sau khi tự cập nhật, khởi động lại", bool(K2) and _goi_tho("GET", "/api/thiet-lap", h={"X-Khoa": K2, "Cookie": CK["v"]})[0] == 200)
    if not K2:
        raise SystemExit("Không thấy bản đã cập nhật chạy lên; dừng các mục sau.")
    goi("POST", "/api/cap-nhat", json.dumps({"hanh_dong": "quay_lai"}).encode(), {"X-Khoa": K2})
    K3 = khoa(90, K2)
    kt(f"bản đã cài quay lại {V0}", K3 and json.loads(goi("GET", "/api/thiet-lap", h={"X-Khoa": K3})[1])["phien_ban"] == V0)
    time.sleep(2)
    kt("tiến trình canh chừng chạy được bằng --chay-tep của bản đóng gói", not os.path.exists(os.path.join(P, "_cap_nhat_loi.txt")))
    tat_may_chu(); srv.kill(); srv = None; time.sleep(1.5)
    # gỡ cài đặt: giữ dữ liệu
    os.makedirs(os.path.join(dl, "du_lieu"), exist_ok=True); open(os.path.join(dl, "du_lieu", "x.txt"), "w").write("dữ liệu")
    subprocess.run([os.path.join(P, "TroLyPhanCongVan.exe"), "--go-cai-dat"], env={**os.environ, "TLCV_GO_TU_DONG": "giu", "TLCV_GOC_DU_LIEU": dl}, timeout=60)
    for _ in range(40):
        if not os.path.exists(P):
            break
        time.sleep(0.25)
    kt("gỡ cài đặt (giữ dữ liệu): xóa chương trình, giữ dữ liệu", not os.path.exists(P) and os.path.exists(os.path.join(dl, "du_lieu", "x.txt")))
    # cài lại rồi gỡ, xóa dữ liệu
    cai(P)
    subprocess.run([os.path.join(P, "TroLyPhanCongVan.exe"), "--go-cai-dat"], env={**os.environ, "TLCV_GO_TU_DONG": "xoa", "TLCV_GOC_DU_LIEU": dl}, timeout=60)
    for _ in range(40):
        if not os.path.exists(P) and not os.path.exists(dl):
            break
        time.sleep(0.25)
    kt("gỡ cài đặt (xóa dữ liệu): xóa cả chương trình và dữ liệu", not os.path.exists(P) and not os.path.exists(dl))
    os.makedirs(os.path.join(T, "khac")); open(os.path.join(T, "khac", "a.txt"), "w").write("x")
    kt("bộ cài từ chối cài đè vào thư mục có tệp lạ", cai(os.path.join(T, "khac")) != 0 and os.path.exists(os.path.join(T, "khac", "a.txt")))
finally:
    tat_may_chu()
    if srv:
        srv.kill()
    gh.shutdown()
    time.sleep(1)
    shutil.rmtree(T, ignore_errors=True)
print("Số mục hỏng:", loi)
sys.exit(bool(loi))
