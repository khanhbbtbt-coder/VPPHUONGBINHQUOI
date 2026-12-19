"""Bộ cài Trợ lý công văn (đóng gói thành TroLyCongVan-CaiDat-<phiên bản>.exe; thư mục, tệp .exe và khóa đăng ký vẫn mang mã cũ TroLyPhanCongVan để giữ dữ liệu và cập nhật).

Cài cho riêng người dùng đang đăng nhập Windows, không cần quyền quản trị:
- chương trình:  %LOCALAPPDATA%\\Programs\\TroLyPhanCongVan
- dữ liệu:       %LOCALAPPDATA%\\TroLyPhanCongVan   (bộ cài không đụng tới; cài lại vẫn dùng tiếp)
- lối tắt ngoài màn hình nền và trong menu Start, mục gỡ cài đặt trong Cài đặt Windows.

Kiểm thử: --thu-muc <đường dẫn> --kiem-thu (không tạo lối tắt, không ghi vào Windows) --tu-dong (không hiện cửa sổ).
"""
import os
import shutil
import socket
import subprocess
import sys
import threading
import zipfile

MA = "TroLyPhanCongVan"
TEN = "Trợ lý công văn"
LOI_TAT = "Trợ lý công văn.lnk"
LOI_TAT_CU = "Trợ lý phân công văn.lnk"  # tên trước bản 1.5.0
NOI = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(NOI, "phien_ban.txt"), encoding="utf-8") as f:
    PHIEN_BAN = f.read().strip()
LAD = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
DU_LIEU = os.path.join(LAD, MA)


def doi_so(ten):
    return sys.argv[sys.argv.index(ten) + 1] if ten in sys.argv and sys.argv.index(ten) + 1 < len(sys.argv) else None


THU_MUC = doi_so("--thu-muc") or os.path.join(LAD, "Programs", MA)
KIEM_THU = "--kiem-thu" in sys.argv
THU_LOI_TAT = doi_so("--thu-loi-tat")  # kiểm thử: tạo lối tắt vào thư mục này, ghi vào khóa đăng ký thử
KHOA_GO = rf"Software\{MA}-KiemThu\Uninstall" if THU_LOI_TAT else rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{MA}"
EXE = os.path.join(THU_MUC, f"{MA}.exe")


def cong_mo(cong):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", cong)) == 0


def tao_lnk(thu_muc_dich):
    import win32com.client
    sh = win32com.client.Dispatch("WScript.Shell")
    tam = os.path.join(thu_muc_dich, "tlcv.tam.lnk")  # WshShortcut không lưu được tên có dấu
    lt = sh.CreateShortcut(tam)
    lt.TargetPath, lt.Arguments, lt.WorkingDirectory = EXE, "", THU_MUC
    lt.WindowStyle = 7
    lt.IconLocation = EXE
    lt.Description = "Trợ lý công văn: tự lấy văn bản đến từ QLVB và đề xuất phân công"
    lt.Save()
    os.replace(tam, os.path.join(thu_muc_dich, LOI_TAT))
    cu = os.path.join(thu_muc_dich, LOI_TAT_CU)
    if os.path.exists(cu):  # cài đè bản có tên cũ
        os.remove(cu)


def dang_ky_go_cai_dat():
    import winreg
    k = winreg.CreateKey(winreg.HKEY_CURRENT_USER, KHOA_GO)
    kb = sum(os.path.getsize(os.path.join(g, t)) for g, _, ts in os.walk(THU_MUC) for t in ts) // 1024
    for ten, gia_tri in (("DisplayName", TEN), ("DisplayVersion", PHIEN_BAN), ("DisplayIcon", EXE), ("InstallLocation", THU_MUC),
                         ("UninstallString", f'"{EXE}" --go-cai-dat')):
        winreg.SetValueEx(k, ten, 0, winreg.REG_SZ, gia_tri)
    for ten, gia_tri in (("NoModify", 1), ("NoRepair", 1), ("EstimatedSize", kb)):
        winreg.SetValueEx(k, ten, 0, winreg.REG_DWORD, gia_tri)
    winreg.CloseKey(k)


def cai(bao=print):
    if cong_mo(8777) and not KIEM_THU:  # khi kiểm thử, bản dùng thật có thể đang chạy song song
        raise RuntimeError("Trợ lý công văn đang chạy. Bấm Tắt công cụ (góc trái dưới giao diện) rồi cài lại.")
    if os.path.isdir(THU_MUC) and os.listdir(THU_MUC) and not os.path.exists(EXE):
        raise RuntimeError(f"Thư mục {THU_MUC} đã có tệp khác, không phải của công cụ. Không cài đè để an toàn.")
    bao("Đang xóa bản cũ…" if os.path.exists(EXE) else "Đang chuẩn bị…")
    if os.path.exists(EXE):
        shutil.rmtree(THU_MUC)
    os.makedirs(THU_MUC, exist_ok=True)
    with zipfile.ZipFile(os.path.join(NOI, "ung_dung.zip")) as z:
        ds = z.infolist()
        for i, m in enumerate(ds, 1):
            dich = os.path.realpath(os.path.join(THU_MUC, m.filename))
            if not dich.startswith(os.path.realpath(THU_MUC) + os.sep):
                raise RuntimeError("Gói cài đặt có tệp không hợp lệ.")
            z.extract(m, THU_MUC)
            if i % 200 == 0 or i == len(ds):
                bao(f"Đang chép tệp {i}/{len(ds)}…")
    if KIEM_THU and THU_LOI_TAT:
        os.makedirs(THU_LOI_TAT, exist_ok=True)
        tao_lnk(THU_LOI_TAT)
        dang_ky_go_cai_dat()
    if not KIEM_THU:
        bao("Đang tạo lối tắt…")
        import win32com.client
        sh = win32com.client.Dispatch("WScript.Shell")
        tao_lnk(sh.SpecialFolders("Desktop"))
        tao_lnk(sh.SpecialFolders("Programs"))
        tao_lnk(sh.SpecialFolders("Startup"))  # tự bật khi đăng nhập Windows; tắt được trong Cài đặt của công cụ
        dang_ky_go_cai_dat()
    bao("Đã cài xong.")


def mo_cong_cu():
    subprocess.Popen([EXE], cwd=THU_MUC, creationflags=0x10)


def giao_dien():
    import tkinter as tk
    from tkinter import ttk
    g = tk.Tk()
    g.title(f"Cài đặt {TEN}")
    g.geometry("520x250")
    g.resizable(False, False)
    try:
        g.iconbitmap(os.path.join(NOI, "logo.ico"))
    except Exception:
        pass
    k = ttk.Frame(g, padding=20)
    k.pack(fill="both", expand=True)
    ttk.Label(k, text=f"{TEN} {PHIEN_BAN}", font=("Segoe UI", 13, "bold")).pack(anchor="w")
    ttk.Label(k, text=f"Chương trình: {THU_MUC}\nDữ liệu: {DU_LIEU} (giữ nguyên khi cài lại)", foreground="#566170", justify="left").pack(anchor="w", pady=(8, 14))
    tt = ttk.Label(k, text="Bấm Cài đặt để bắt đầu.")
    tt.pack(anchor="w")
    tien = ttk.Progressbar(k, mode="indeterminate")
    tien.pack(fill="x", pady=8)
    nut = ttk.Frame(k)
    nut.pack(anchor="e", side="bottom")
    b_cai = ttk.Button(nut, text="Cài đặt")
    b_dong = ttk.Button(nut, text="Hủy", command=g.destroy)
    b_cai.pack(side="left", padx=4)
    b_dong.pack(side="left")

    def bao(chu):
        g.after(0, lambda: tt.config(text=chu))

    def xong(loi):
        tien.stop()
        if loi:
            tt.config(text=loi, foreground="#A8231C")
            b_cai.config(state="normal", text="Thử lại")
            b_dong.config(text="Đóng")
            return
        tt.config(text="Đã cài xong. Lối tắt Trợ lý công văn có ngoài màn hình nền và trong menu Start.")
        b_cai.config(state="normal", text="Mở công cụ", command=lambda: (mo_cong_cu(), g.destroy()))
        b_dong.config(text="Đóng")

    def bat_dau():
        b_cai.config(state="disabled")
        tien.start(12)

        def chay():
            try:
                cai(bao)
                g.after(0, lambda: xong(None))
            except Exception as e:
                ghi_loi()
                m = (str(e) or type(e).__name__) + f"\nChi tiết lỗi ghi trong {NHAT_KY}"
                g.after(0, lambda: xong(m))
        threading.Thread(target=chay, daemon=True).start()
    b_cai.config(command=bat_dau)
    g.mainloop()


NHAT_KY = os.path.join(os.environ.get("TEMP") or LAD, "TroLyPhanCongVan-CaiDat.log")


def ghi_loi():
    """Bộ cài không có cửa sổ dòng lệnh: lỗi được ghi ra tệp nhật ký để biết vì sao không cài được."""
    import traceback
    try:
        with open(NHAT_KY, "a", encoding="utf-8") as f:
            f.write(f"--- {PHIEN_BAN} -> {THU_MUC}\n{traceback.format_exc()}\n")
    except OSError:
        pass


if __name__ == "__main__":
    if "--tu-dong" in sys.argv:
        try:
            cai()
        except BaseException:
            ghi_loi()
            sys.exit(1)
    else:
        try:
            giao_dien()
        except Exception:
            ghi_loi()
            import ctypes  # báo bằng hộp thoại của Windows rồi thoát, không để PyInstaller hiện hộp lỗi treo
            ctypes.windll.user32.MessageBoxW(None, f"Bộ cài gặp lỗi. Chi tiết ghi trong {NHAT_KY}", f"Cài đặt {TEN}", 0x10)
            sys.exit(1)
