"""Đóng gói bộ cài: python dong_goi/dong_goi.py

1. PyInstaller gói Python và thư viện thành thư mục TroLyPhanCongVan (tệp .exe + _internal).
2. Chép mã của công cụ ra cạnh tệp .exe (để tự cập nhật được), ghi ban_cai_dat.txt.
3. Nén thư mục đó và gói cùng cai_dat.py thành một tệp TroLyPhanCongVan-CaiDat-<phiên bản>.exe.
Kết quả: dong_goi/ket_qua/
"""
import base64
import io
import os
import shutil
import subprocess
import sys
import zipfile

DG = os.path.dirname(os.path.abspath(__file__))
GOC = os.path.dirname(DG)
XAY = os.path.join(DG, "_xay")
KQ = os.path.join(DG, "ket_qua")
sys.path.insert(0, GOC)
import phat_hanh  # noqa: E402
from phien_ban import PHIEN_BAN  # noqa: E402


def chay(*lenh):
    print(">", " ".join(lenh[:6]), "…")
    r = subprocess.run([sys.executable, "-m", "PyInstaller", *lenh], cwd=XAY, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-6000:])
        sys.exit("PyInstaller lỗi.")
    canh = [d for d in r.stderr.splitlines() if " ERROR" in d or "WARNING: Hidden import" in d]
    for d in canh[:20]:
        print("  ", d)


def main():
    chi_bo_cai = "--chi-bo-cai" in sys.argv and os.path.exists(os.path.join(XAY, "ung_dung.zip"))
    os.makedirs(KQ, exist_ok=True)
    if chi_bo_cai:  # chỉ gói lại bộ cài, dùng lại chương trình đã đóng gói
        return goi_bo_cai(os.path.join(XAY, "ung_dung.zip"), os.path.join(XAY, "dist", "TroLyPhanCongVan"))
    shutil.rmtree(XAY, ignore_errors=True)
    os.makedirs(XAY)
    from PIL import Image
    with open(os.path.join(GOC, "cau_hinh", "logo.b64"), encoding="ascii") as f:
        Image.open(io.BytesIO(base64.b64decode(f.read()))).save(os.path.join(XAY, "logo.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    # 1. chương trình
    chay("--noconfirm", "--clean", "--onedir", "--windowed", "--name", "TroLyPhanCongVan", "--icon", "logo.ico",
         "--distpath", os.path.join(XAY, "dist"), "--workpath", os.path.join(XAY, "build"), "--specpath", XAY,
         "--paths", DG, "--hidden-import", "phu_thuoc", "--collect-all", "playwright", "--collect-data", "docx",
         "--exclude-module", "tkinter", "--exclude-module", "matplotlib", "--exclude-module", "numpy",
         os.path.join(GOC, "chay.py"))
    ung = os.path.join(XAY, "dist", "TroLyPhanCongVan")
    # 2. mã công cụ cạnh .exe
    tep = phat_hanh.danh_sach_tep(GOC) + ["cap_nhat.json"]
    for r in tep:
        dich = os.path.join(ung, *r.split("/"))
        os.makedirs(os.path.dirname(dich), exist_ok=True)
        shutil.copy2(os.path.join(GOC, *r.split("/")), dich)
    with open(os.path.join(ung, "ban_cai_dat.txt"), "w", encoding="utf-8") as f:
        f.write(PHIEN_BAN)
    # 3. nén và gói bộ cài
    zp = os.path.join(XAY, "ung_dung.zip")
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for g, _, ts in os.walk(ung):
            for t in ts:
                p = os.path.join(g, t)
                z.write(p, os.path.relpath(p, ung))
    goi_bo_cai(zp, ung)


def goi_bo_cai(zp, ung):
    with open(os.path.join(XAY, "phien_ban.txt"), "w", encoding="utf-8") as f:
        f.write(PHIEN_BAN)
    ten = f"TroLyPhanCongVan-CaiDat-{PHIEN_BAN}"
    chay("--noconfirm", "--onefile", "--windowed", "--name", ten, "--icon", "logo.ico",
         "--distpath", KQ, "--workpath", os.path.join(XAY, "build_cai"), "--specpath", XAY,
         "--add-data", f"{zp};.", "--add-data", f"{os.path.join(XAY, 'phien_ban.txt')};.", "--add-data", f"{os.path.join(XAY, 'logo.ico')};.",
         "--hidden-import", "win32com.client", os.path.join(DG, "cai_dat.py"))
    exe = os.path.join(KQ, ten + ".exe")
    print(f"Xong: {exe}  ({os.path.getsize(exe) / 1048576:.0f} MB)")
    print(f"Chương trình sau khi cài: {sum(os.path.getsize(os.path.join(g, t)) for g, _, ts in os.walk(ung) for t in ts) / 1048576:.0f} MB")


if __name__ == "__main__":
    main()
