"""Tệp khởi chạy cho bản cài đặt (đóng gói thành TroLyPhanCongVan.exe).

Bộ cài chứa sẵn Python và thư viện; mã của công cụ (may_chu.py, giao_dien.html, ...) nằm cạnh tệp .exe
để phần tự cập nhật thay được mà không cần cài lại.
  TroLyPhanCongVan.exe                 -> chạy công cụ
  TroLyPhanCongVan.exe --chay-tep X.py -> chạy một tệp Python (dùng cho tiến trình canh chừng khi cập nhật)
"""
import os
import runpy
import sys

GOC = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--chay-tep":
        tep = sys.argv[2]
        sys.argv = [tep] + sys.argv[3:]
        runpy.run_path(tep, run_name="__main__")
    else:
        sys.path.insert(0, GOC)
        os.chdir(GOC)
        sys.argv = [os.path.join(GOC, "may_chu.py")] + sys.argv[1:]
        runpy.run_path(os.path.join(GOC, "may_chu.py"), run_name="__main__")
