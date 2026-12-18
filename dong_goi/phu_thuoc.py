"""Chỉ để PyInstaller biết cần gói những thư viện nào.

Mã của công cụ nằm ngoài tệp .exe (để tự cập nhật được), nên PyInstaller không tự thấy các thư viện nó dùng.
Hàm dưới đây không bao giờ được gọi; PyInstaller chỉ đọc các dòng import.
Thêm thư viện mới cho công cụ thì thêm vào đây và phát hành kèm --ban-cai-toi-thieu.
"""


def _khong_goi():
    import argparse, base64, concurrent.futures, ctypes, glob, hashlib, html.parser, http.client, http.server  # noqa: E401,F401
    import io, json, re, secrets, shutil, socket, sqlite3, subprocess, tempfile, threading, time  # noqa: E401,F401
    import unicodedata, urllib.error, urllib.parse, urllib.request, webbrowser, winreg  # noqa: E401,F401
    from datetime import date, datetime  # noqa: F401
    import pymupdf  # noqa: F401  đọc PDF
    import docx  # noqa: F401  đọc DOCX
    import openpyxl  # noqa: F401  đọc, xuất Excel
    from openpyxl.styles import Alignment, Font, PatternFill  # noqa: F401
    from PIL import Image  # noqa: F401  biểu tượng lối tắt
    import pythoncom, pywintypes, win32com.client  # noqa: E401,F401  lối tắt Windows
    from playwright.sync_api import sync_playwright  # noqa: F401  đọc QLVB trong Chrome
