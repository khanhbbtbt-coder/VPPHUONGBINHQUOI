"""Phát hành phiên bản mới của Trợ lý công văn.

    python phat_hanh.py 1.0.1 "Ghi chú thay đổi"
    python phat_hanh.py 1.0.1 "Ghi chú" --ban-cai-toi-thieu 1.1.0   # bản cần cài lại bằng bộ cài mới
    python phat_hanh.py 1.0.1 "Ghi chú" --khong-day                 # chỉ commit, gắn nhãn trên máy

Các bước: chạy kiểm thử -> ghi phien_ban.py -> tạo bản kê cap_nhat.json (mã SHA-256 từng tệp)
-> commit -> gắn nhãn v<phiên bản> -> đẩy nhãn rồi đẩy nhánh main lên GitHub.
Các máy đã cài sẽ thấy phiên bản mới trong vòng 6 giờ, hoặc ngay khi bấm Kiểm tra cập nhật.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import date

GOC = os.path.dirname(os.path.abspath(__file__))
KHONG_PHAT_HANH = {"phat_hanh.py", "cap_nhat.json"}


def danh_sach_tep(goc=GOC):
    """Các tệp chương trình được cập nhật cho người dùng (không gồm kiểm thử, dữ liệu, tệp phát hành)."""
    import cap_nhat
    ra = []
    for mau in ("*.py", "*.html", "*.bat", "*.md", "requirements.txt", "cau_hinh/*.json", "cau_hinh/*.b64"):
        for p in glob.glob(os.path.join(goc, mau)):
            r = os.path.relpath(p, goc).replace("\\", "/")
            if r not in KHONG_PHAT_HANH and cap_nhat.hop_le(r):
                ra.append(r)
    return sorted(set(ra))


def tao_ban_ke(goc, phien_ban, ghi_chu, ban_cai_toi_thieu=""):
    tep = {}
    for r in danh_sach_tep(goc):
        with open(os.path.join(goc, *r.split("/")), "rb") as f:
            tep[r] = hashlib.sha256(f.read()).hexdigest()
    bk = dict(phien_ban=phien_ban, ngay=date.today().strftime("%d/%m/%Y"), ghi_chu=ghi_chu, ban_cai_toi_thieu=ban_cai_toi_thieu, tep=tep)
    with open(os.path.join(goc, "cap_nhat.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(bk, f, ensure_ascii=False, indent=1)
    return bk


def ghi_phien_ban(goc, v):
    with open(os.path.join(goc, "phien_ban.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f'PHIEN_BAN = "{v}"\n')


def git(*a):
    r = subprocess.run(["git", *a], cwd=GOC, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(f"Lỗi git {' '.join(a)}:\n{r.stderr.strip()}")
    return r.stdout.strip()


def main():
    ap = argparse.ArgumentParser(description="Phát hành phiên bản mới lên GitHub.")
    ap.add_argument("phien_ban", help="Số phiên bản mới, dạng 1.0.1")
    ap.add_argument("ghi_chu", help="Thay đổi trong phiên bản này (người dùng sẽ thấy)")
    ap.add_argument("--ban-cai-toi-thieu", default="", help="Bộ cài tối thiểu, khi bản mới cần thư viện mới")
    ap.add_argument("--khong-day", action="store_true", help="Không đẩy lên GitHub")
    ap.add_argument("--bo-kiem-thu", action="store_true", help="Bỏ qua kiểm thử (chỉ khi vừa chạy đủ kiểm thử)")
    ap.add_argument("--mo-ta", default="", help="Mô tả chi tiết thêm vào commit")
    a = ap.parse_args()
    sys.path.insert(0, GOC)
    from phien_ban import PHIEN_BAN
    import cap_nhat
    if not re.fullmatch(r"\d+\.\d+\.\d+", a.phien_ban) or cap_nhat.so(a.phien_ban) <= cap_nhat.so(PHIEN_BAN):
        sys.exit(f"Phiên bản mới phải dạng x.y.z và lớn hơn phiên bản hiện tại {PHIEN_BAN}.")
    if git("tag", "-l", f"v{a.phien_ban}"):
        sys.exit(f"Nhãn v{a.phien_ban} đã có.")
    if not a.bo_kiem_thu:
        for t in ("kiem_thu/thu_phan.py", "kiem_thu/thu_may_chu.py", "kiem_thu/thu_cap_nhat.py", "kiem_thu/thu_noi_dung.py"):
            print("Kiểm thử", t, "...")
            r = subprocess.run([sys.executable, t], cwd=GOC, capture_output=True, text=True, encoding="utf-8",
                               env={**os.environ, "PYTHONUTF8": "1"})
            if r.returncode:
                sys.exit(f"Kiểm thử {t} hỏng, không phát hành:\n{r.stdout[-2000:]}")
    ghi_phien_ban(GOC, a.phien_ban)
    bk = tao_ban_ke(GOC, a.phien_ban, a.ghi_chu, a.ban_cai_toi_thieu)
    git("add", "-A")
    git("commit", "-q", "-m", f"Phát hành {a.phien_ban}: {a.ghi_chu}" + (f"\n\n{a.mo_ta}" if a.mo_ta else "")
        + "\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
    git("tag", "-a", f"v{a.phien_ban}", "-m", f"Phiên bản {a.phien_ban}: {a.ghi_chu}")
    print(f"Đã commit và gắn nhãn v{a.phien_ban} ({len(bk['tep'])} tệp).")
    if a.khong_day:
        print("Chưa đẩy lên GitHub (--khong-day).")
        return
    git("push", "origin", f"v{a.phien_ban}")  # đẩy nhãn trước để tệp có sẵn khi máy khác thấy bản kê mới
    git("push", "origin", "main")
    print(f"Đã đẩy phiên bản {a.phien_ban} lên GitHub. Các máy đã cài sẽ thấy trong vòng 6 giờ.")


if __name__ == "__main__":
    main()
