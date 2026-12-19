"""Tệp khởi chạy cho bản cài đặt (đóng gói thành TroLyPhanCongVan.exe).

Bộ cài chứa sẵn Python và thư viện; mã của công cụ (may_chu.py, giao_dien.html, ...) nằm cạnh tệp .exe
để phần tự cập nhật thay được mà không cần cài lại.
  TroLyPhanCongVan.exe                 -> chạy công cụ (chạy nền, không có cửa sổ dòng lệnh; tắt bằng nút Tắt công cụ)
  TroLyPhanCongVan.exe --chay-tep X.py -> chạy một tệp Python (dùng cho tiến trình canh chừng khi cập nhật)
  TroLyPhanCongVan.exe --go-cai-dat    -> gỡ cài đặt (Windows gọi lệnh này từ mục Gỡ cài đặt)
"""
import os
import runpy
import sys

GOC = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
TEN = "Trợ lý công văn"
MA = "TroLyPhanCongVan"
LOI_TAT = "Trợ lý công văn.lnk"
LOI_TAT_CU = "Trợ lý phân công văn.lnk"  # tên trước bản 1.5.0


def _chu_tieng_viet():
    """Bản đóng gói chạy nền, không có cửa sổ dòng lệnh (sys.stdout là None): ghi mọi dòng in ra tệp chay.txt
    trong thư mục dữ liệu, để lệnh print không làm sập công cụ. Có cửa sổ thì đặt UTF-8 để in được tiếng Việt."""
    if sys.stdout is None or sys.stderr is None:
        thu_muc = os.path.join(os.environ.get("TLCV_GOC_DU_LIEU") or os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), MA), "du_lieu")
        try:
            os.makedirs(thu_muc, exist_ok=True)
            p = os.path.join(thu_muc, "chay.txt")
            if os.path.exists(p) and os.path.getsize(p) > 500_000:
                os.replace(p, p + ".cu")
            tep = open(p, "a", encoding="utf-8", errors="replace", buffering=1)
        except OSError:
            tep = open(os.devnull, "w", encoding="utf-8")
        sys.stdout = sys.stdout or tep
        sys.stderr = sys.stderr or tep
    try:
        import ctypes
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
    except Exception:
        pass
    for luong in (sys.stdout, sys.stderr):
        try:
            luong.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    os.environ.setdefault("PYTHONUTF8", "1")


def _hoi(chu, kieu):
    tu_dong = os.environ.get("TLCV_GO_TU_DONG")  # kiểm thử: "giu" hoặc "xoa", không hiện hộp thoại
    if tu_dong:
        return 6 if (kieu & 0x4 and tu_dong == "xoa") else (7 if kieu & 0x4 else 1)
    import ctypes
    return ctypes.windll.user32.MessageBoxW(None, chu, TEN, kieu)


def _cong_mo(cong):
    import socket
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", cong)) == 0


def go_cai_dat():
    import shutil
    import subprocess
    du_lieu = os.environ.get("TLCV_GOC_DU_LIEU") or os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), MA)
    if _hoi(f"Gỡ {TEN} khỏi máy này?", 0x1 | 0x20) != 1:
        return
    if _cong_mo(8777) and not os.environ.get("TLCV_GO_TU_DONG"):
        _hoi("Công cụ đang chạy. Bấm Tắt công cụ (góc trái dưới giao diện) rồi gỡ lại.", 0x30)
        return
    xoa = _hoi(f"Xóa luôn dữ liệu của công cụ (văn bản đã lấy, quyết định phân công, cấu hình, phiên đăng nhập QLVB) trong\n{du_lieu}?\n\n"
               "Chọn No để giữ lại; cài lại sau vẫn dùng tiếp được.", 0x4 | 0x20 | 0x100) == 6
    if xoa and _cong_mo(9222) and not os.environ.get("TLCV_GO_TU_DONG"):
        _hoi("Cửa sổ Chrome của công cụ đang mở. Đóng cửa sổ đó rồi gỡ lại để xóa được dữ liệu.", 0x30)
        return
    if not os.environ.get("TLCV_GO_TU_DONG"):
        try:
            import win32com.client
            sh = win32com.client.Dispatch("WScript.Shell")
            for noi in ("Desktop", "Programs", "Startup"):
                for ten in (LOI_TAT, LOI_TAT_CU):
                    p = os.path.join(sh.SpecialFolders(noi), ten)
                    if os.path.exists(p):
                        os.remove(p)
        except Exception:
            pass
        try:
            import winreg
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{MA}")
        except OSError:
            pass
    # Không xóa được tệp .exe đang chạy: giao cho cmd xóa sau khi tiến trình này thoát.
    if not os.path.exists(os.path.join(GOC, f"{MA}.exe")) and not os.environ.get("TLCV_GO_TU_DONG"):
        return  # an toàn: chỉ xóa đúng thư mục có chương trình
    lenh = f'ping 127.0.0.1 -n 3 >nul & rmdir /s /q "{GOC}"' + (f' & rmdir /s /q "{du_lieu}"' if xoa else "")
    # Truyền nguyên chuỗi (không dùng danh sách) để Python không chèn \" mà cmd.exe không hiểu; /s: chỉ bỏ cặp ngoặc ngoài cùng.
    subprocess.Popen(f'cmd.exe /s /c "{lenh}"', cwd=os.environ.get("TEMP") or os.path.dirname(GOC), creationflags=0x08000000)
    _hoi(f"Đã gỡ {TEN}." + (" Dữ liệu cũng đã được xóa." if xoa else f" Dữ liệu vẫn giữ trong {du_lieu}."), 0x40)
    shutil.rmtree(os.path.join(GOC, "_cap_nhat_tam"), ignore_errors=True)


if __name__ == "__main__":
    _chu_tieng_viet()
    if "--go-cai-dat" in sys.argv:
        go_cai_dat()
    elif len(sys.argv) > 2 and sys.argv[1] == "--chay-tep":
        tep = sys.argv[2]
        sys.argv = [tep] + sys.argv[3:]
        runpy.run_path(tep, run_name="__main__")
    else:
        sys.path.insert(0, GOC)
        os.chdir(GOC)
        sys.argv = [os.path.join(GOC, "may_chu.py")] + sys.argv[1:]
        runpy.run_path(os.path.join(GOC, "may_chu.py"), run_name="__main__")
