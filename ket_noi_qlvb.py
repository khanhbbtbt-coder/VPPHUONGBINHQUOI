"""Bộ kết nối QLVB: đọc bảng danh sách văn bản đến NGAY TRONG Chrome bạn đã đăng nhập,
rồi nạp vào Trợ lý công văn đang chạy trên máy này.

Quan trọng:
- Chạy hoàn toàn trên máy bạn. Không gửi nội dung công văn cho Claude hay ra Internet.
- Chỉ ĐỌC bảng danh sách. Không bấm nút, không gửi, không chuyển văn bản trên QLVB.
- Không nhập mật khẩu, không giải mã xác nhận. Bạn tự đăng nhập; công cụ chỉ đọc bảng đã hiện.

Hai cách lấy HTML của trang danh sách:
  1. Từ Chrome đang mở (cần mở Chrome bằng Mo-Chrome-QLVB.bat để có cổng gỡ lỗi).
  2. Từ một tệp .html bạn tự lưu lại (Ctrl+S trang danh sách) — dùng khi cách 1 bị chặn:
       python ket_noi_qlvb.py --tu-html "duong_dan.html"
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from urllib.parse import urlparse
from html.parser import HTMLParser

import xu_ly

SERVER = os.environ.get("TLCV_SERVER", "http://127.0.0.1:8777")
CDP = os.environ.get("TLCV_CDP", "http://127.0.0.1:9222")
MIEN = "qlvb.tphcm.gov.vn"

# Ghép cột theo tên tiêu đề — GIỮ KHỚP với bảng COT trong giao_dien.html.
COT = {
    "so_ky_hieu": ["so ky hieu", "so/ky hieu", "so, ky hieu", "so hieu", "ky hieu", "so van ban", "so vb", "so cong van"],
    "so_den": ["so den"],  # trước 1.8.0 "Số đến" bị ghép nhầm vào số ký hiệu (cột Số đến đứng trước); xem _so_cu
    "trich_yeu": ["trich yeu", "noi dung", "trich yeu noi dung"],
    "co_quan": ["co quan ban hanh", "don vi ban hanh", "noi ban hanh", "noi gui", "don vi gui", "co quan", "noi phat hanh"],
    "ngay": ["ngay ban hanh", "ngay van ban", "ngay vb", "ngay ky", "ngay den"],
    "han": ["han xu ly", "han giai quyet", "thoi han", "han hoan thanh", "han"],
    "do_mat": ["do mat", "muc do mat"],
    "do_khan": ["do khan", "muc do khan"],
}


class LoiKetNoi(Exception):
    """Lỗi có mã để máy chủ hiển thị đúng việc cần làm: chua_mo_chrome, chua_mo_qlvb, can_dang_nhap, khong_thay_ds."""
    def __init__(self, ma, thong_diep):
        super().__init__(thong_diep)
        self.ma = ma


class BangHTML(HTMLParser):
    """Gom mọi <table> trên trang thành danh sách bảng, mỗi bảng là danh sách hàng, mỗi hàng là danh sách ô."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.bang, self._b, self._h, self._o, self._sau = [], None, None, None, 0

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._b = []
        elif tag == "tr" and self._b is not None:
            self._h = []
        elif tag in ("td", "th") and self._h is not None:
            self._o, self._sau = [], 0
        elif tag in ("br", "p", "div") and self._o is not None and self._o:
            self._sau = 1

    def handle_endtag(self, tag):
        if tag == "table" and self._b is not None:
            if self._b:
                self.bang.append(self._b)
            self._b = None
        elif tag == "tr" and self._h is not None:
            self._b.append(self._h)
            self._h = None
        elif tag in ("td", "th") and self._o is not None:
            self._h.append(xu_ly.gon(" ".join(self._o)))
            self._o = None

    def handle_data(self, d):
        if self._o is not None and d.strip():
            if self._sau:
                self._o.append(" ")
                self._sau = 0
            self._o.append(d)


def chon_bang(html):
    bangs = BangHTML(); bangs.feed(html)
    ung = []
    for b in bangs.bang:
        if len(b) < 2:
            continue
        rong = max(len(h) for h in b)
        if rong < 2:
            continue
        diem_tieu_de = max((khop_tieu_de(h)[1] for h in b[:3]), default=0)
        ung.append((diem_tieu_de, len(b), b))
    if not ung:
        return None, None, 0
    ung.sort(key=lambda x: (x[0], x[1]), reverse=True)
    diem, _, b = ung[0]
    # dòng tiêu đề: trong 3 dòng đầu, dòng khớp nhiều cột nhất
    i_td = max(range(min(3, len(b))), key=lambda i: khop_tieu_de(b[i])[1])
    return b[i_td], b[i_td + 1:], diem


def khop_tieu_de(hang):
    """Trả về (ánh xạ cột -> chỉ số, số cột khớp) cho một dòng tiêu đề."""
    m = {}
    for i, o in enumerate(hang):
        b = xu_ly.bo_dau(o)
        for k, dong_nghia in COT.items():
            if k not in m.values() and any(b == x or b.startswith(x + " ") for x in dong_nghia):
                m[i] = k
                break
    # ngược lại: cột -> chỉ số
    cot = {}
    for i, k in m.items():
        cot.setdefault(k, i)
    return cot, len(cot)


def thanh_dong(tieu_de, hang_du_lieu):
    cot, so = khop_tieu_de(tieu_de)
    if "trich_yeu" not in cot:
        rong = max((len(h) for h in hang_du_lieu), default=0)
        cot["trich_yeu"] = max(range(rong), key=lambda i: sum(len(h[i]) for h in hang_du_lieu if i < len(h)), default=0) if rong else 0
    # Khóa nhận diện văn bản (bam) trước 1.8.0 dùng cột đầu tiên khớp "số ký hiệu" hoặc "số đến": giữ nguyên để không sinh trùng.
    cu = min((cot[k] for k in ("so_ky_hieu", "so_den") if k in cot), default=None)
    dong = []
    for h in hang_du_lieu:
        if not any(x.strip() for x in h):
            continue
        d = {k: (h[i] if i < len(h) else "") for k, i in cot.items()}
        if cu is not None:
            d["_so_cu"] = h[cu] if cu < len(h) else ""
        dong.append(d)
    return cot, dong


def nap(dong):
    if not dong:
        print("Không có dòng dữ liệu nào trong bảng. Mở đúng trang danh sách văn bản đến rồi thử lại.")
        return
    try:
        khoa = re.search(r'KHOA="([^"]+)"', urllib.request.urlopen(SERVER + "/", timeout=10).read().decode()).group(1)
    except Exception:
        sys.exit(f"Không thấy Trợ lý công văn ở {SERVER}. Mở Khoi-dong.bat trước.")
    r = urllib.request.Request(SERVER + "/api/bang", json.dumps({"dong": dong}).encode(),
                               {"Content-Type": "application/json", "X-Khoa": khoa, "Host": SERVER.split("//")[1]})
    kq = json.loads(urllib.request.urlopen(r, timeout=60).read())
    if "loi" in kq:
        sys.exit("Công cụ báo lỗi: " + kq["loi"])
    print(f"Xong. Thêm {kq['moi']} văn bản" + (f", bỏ {kq['trung']} đã có" if kq['trung'] else "")
          + (f", loại {kq['mat']} văn bản có dấu mật" if kq['mat'] else "")
          + (f", bỏ {kq['bo']} dòng không có trích yếu" if kq['bo'] else "") + ".")
    print(f"Mở {SERVER}/ , vào mục Duyệt phân công để xem đề xuất.")


DOC_QLVB_JS = r"""() => {
  const bang = document.querySelector("#div_data_list table#dt_basic") || document.querySelector("table#dt_basic");
  if (!bang) return null;
  const sach = t => (t || "").replace(/\s+/g, " ").trim();
  const hang_td = bang.tHead && bang.tHead.rows.length ? bang.tHead.rows[bang.tHead.rows.length - 1] : bang.rows[0];
  const td = [...hang_td.cells].map(c => sach(c.textContent));
  const dong = [...bang.tBodies].flatMap(b => [...b.rows]).filter(r => r !== hang_td && r.cells.length > 3).map(r => [...r.cells].map(c => {
    const day_du = c.querySelector(".trichyeu_vbden_detail");          // trích yếu đầy đủ
    if (day_du) return sach(day_du.textContent);
    const x = c.cloneNode(true);
    x.querySelectorAll("[id^=label_check_phuc_dap], [class*=tooltiptext], script, style").forEach(n => n.remove());
    return sach(x.textContent);
  }));
  const trang = [...document.querySelectorAll("ul.pagination a")].map(a => sach(a.textContent)).filter(t => /^\d+$/.test(t)).map(Number);
  const dang = document.querySelector("ul.pagination li.active");
  return {td, dong, trang_cuoi: trang.length ? Math.max(...trang) : 1, trang_hien: dang && /^\d+$/.test(sach(dang.textContent)) ? +sach(dang.textContent) : 1};
}"""


def _cho(pg, fr, truoc, giay=10):
    """Chờ bảng tải lại sau khi đổi trang: số dòng hoặc dòng đầu thay đổi."""
    try:
        pg.wait_for_load_state("networkidle", timeout=giay * 1000)
    except Exception:
        pass
    for _ in range(giay * 4):
        try:
            kq = fr.evaluate(DOC_QLVB_JS)
        except Exception:
            kq = None
        if kq and kq["dong"] and (len(kq["dong"]) != len(truoc["dong"]) or kq["dong"][0] != truoc["dong"][0]):
            return kq
        pg.wait_for_timeout(250)
    return fr.evaluate(DOC_QLVB_JS)


def doc_qlvb(pg, fr, kq, toi_da_trang=40):
    """Đặt 50 dòng mỗi trang rồi lật lần lượt từng trang. Chỉ điều hướng danh sách, không mở hay chuyển văn bản nào."""
    o = fr.query_selector("#selectPageRec")
    if o and o.is_visible():
        lon = max((int(x) for x in fr.eval_on_selector("#selectPageRec", "s => [...s.options].map(o => o.value)") if str(x).isdigit()), default=0)
        if lon and str(lon) != fr.eval_on_selector("#selectPageRec", "s => s.value"):
            fr.select_option("#selectPageRec", str(lon))
            kq = _cho(pg, fr, kq)
    def toi_trang(n, kq):
        nut = [a for a in fr.query_selector_all("ul.pagination a") if (a.text_content() or "").strip() == str(n)]
        if not nut:
            return None
        nut[0].click()
        return _cho(pg, fr, kq)
    if kq.get("trang_hien", 1) != 1:  # lần trước có thể dừng ở trang sau
        kq = toi_trang(1, kq) or kq
    tat_ca, da_thay = [], set()
    def gom(k):
        for d in k["dong"]:
            if tuple(d) not in da_thay:
                da_thay.add(tuple(d)); tat_ca.append(d)
    gom(kq)
    cuoi = kq["trang_cuoi"]
    n = 2
    while n <= min(cuoi, toi_da_trang):
        moi = toi_trang(n, kq)
        if moi is None:
            break
        kq = moi
        gom(kq)
        cuoi = max(cuoi, kq["trang_cuoi"])
        n += 1
    if cuoi > 1:
        toi_trang(1, kq)  # để lại danh sách ở trang 1
    return kq["td"], tat_ca, cuoi


MENU_VB_DEN = [re.compile(r"^\s*Văn bản đến chờ xử lý(\s*\(\d+\))?\s*$"), re.compile(r"^\s*Văn bản đến(\s*\(\d+\))?\s*$")]
TRANG_QLVB = "https://qlvb.tphcm.gov.vn/qlvbdh/main"
TEN_THE = "tlcv-doc"  # công cụ chỉ đọc trên thẻ mang tên này, không đụng thẻ QLVB bạn đang làm việc
DEM_MENU_JS = r"""() => {
  const t = [...document.querySelectorAll("a, span, li")].map(e => (e.textContent || "").replace(/\s+/g, " ").trim());
  for (const re of [/^Văn bản đến chờ xử lý \((\d+)\)$/, /^Văn bản đến \((\d+)\)$/])
    for (const s of t) { const m = re.exec(s); if (m) return +m[1]; }
  return null;
}"""


def _co_bang(pg):
    for fr in pg.frames:
        try:
            if fr.query_selector("table#dt_basic tbody tr"):
                return True
        except Exception:
            pass
    return False


def _dang_nhap(pg):
    try:
        f = pg.query_selector("#form_login_qlvb")
        return bool(f and f.is_visible())
    except Exception:
        return False


def _the_ten(tr, ten, tao=True):
    """Tìm thẻ QLVB mang tên `ten`; chưa có thì mở mới. Trả về (thẻ, có phải mới mở không)."""
    for c in tr.contexts:
        for pg in c.pages:
            if MIEN in (pg.url or ""):
                try:
                    if pg.evaluate("window.name") == ten:
                        return pg, False
                except Exception:
                    pass
    if not tao:
        return None, False
    ctx = tr.contexts[0] if tr.contexts else tr.new_context()
    pg = ctx.new_page()
    pg.goto(TRANG_QLVB, wait_until="domcontentloaded", timeout=30000)
    pg.evaluate(f"window.name = '{ten}'")
    return pg, True


def the_cong_cu(tr):
    """Thẻ QLVB riêng của công cụ để đọc. Mới mở thì trả thẻ công cụ lên trước như cũ."""
    pg, moi = _the_ten(tr, TEN_THE)
    if not moi:
        return pg
    for c in tr.contexts:  # trả lại thẻ công cụ lên trước để không giành màn hình của bạn
        for khac in c.pages:
            if (khac.url or "").startswith("http://127.0.0.1:"):
                khac.bring_to_front()
                break
    return pg


def mo_danh_sach_moi(pg, ten=TEN_THE):
    """Tải lại trang chủ QLVB trên thẻ của công cụ rồi bấm menu Văn bản đến. Trả về số trên menu (hoặc None)."""
    pg.goto(TRANG_QLVB, wait_until="domcontentloaded", timeout=30000)
    try:
        pg.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    if pg.evaluate("window.name") != ten:
        pg.evaluate(f"window.name = '{ten}'")
    if _dang_nhap(pg):
        raise LoiKetNoi("can_dang_nhap", "QLVB đang chờ đăng nhập. Đăng nhập ở thẻ QLVB trong cửa sổ Chrome của công cụ, công cụ sẽ tự lấy tiếp.")
    tong = None
    try:
        tong = pg.evaluate(DEM_MENU_JS)
    except Exception:
        pass
    if tong == 0:
        return 0
    for _ in range(3):
        for mau in MENU_VB_DEN:
            nut = [a for a in pg.query_selector_all("a") if a.is_visible() and mau.match(a.text_content() or "")]
            if nut:
                nut[0].click()
                try:
                    pg.wait_for_selector("table#dt_basic tbody tr", timeout=8000)
                    return tong
                except Exception:
                    break
        pg.wait_for_timeout(1500)
    return tong


def doc_tu_chrome():
    """Trả về (bảng đã đọc hoặc None, danh sách (nhãn khung, HTML), số trên menu). Không mở, không chuyển văn bản nào."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise LoiKetNoi("thieu_playwright", "Máy chưa cài Playwright. Mở PowerShell gõ: pip install playwright")
    ra, bang, tong = [], None, None
    with sync_playwright() as p:
        try:
            tr = p.chromium.connect_over_cdp(CDP, timeout=8000)
        except Exception:
            raise LoiKetNoi("chua_mo_chrome", "Cửa sổ Chrome của công cụ đang đóng.")
        pg = the_cong_cu(tr)
        tong = mo_danh_sach_moi(pg)
        if tong == 0:
            return dict(td=[], dong=[], trang=0), [], 0
        for fr in pg.frames:  # QLVB có thể đặt danh sách trong khung con
            try:
                kq = fr.evaluate(DOC_QLVB_JS)
                if kq and kq["dong"] and bang is None:
                    td, dong, so_trang = doc_qlvb(pg, fr, kq)
                    bang = dict(td=td, dong=dong, trang=so_trang)
                ra.append((urlparse(fr.url).path or "(khung)", fr.evaluate("document.body ? document.body.outerHTML : ''")))
            except Exception:
                continue
        # Không gọi tr.close(): chỉ ngắt kết nối khi thoát, không đóng Chrome của bạn.
    return bang, ra, tong


# ---------------- Điền sẵn hộp chuyển xử lý (bạn tự bấm Chuyển) ----------------
TEN_DIEN = "tlcv-dien"  # thẻ riêng để điền sẵn; lần tự lấy định kỳ không đụng vào thẻ này
HOP = "#dsChuyenTiepModal"
NHOM_CHON = {"chu_tri": "rdo_chuyentiep", "phoi_hop": "chk_chuyentiep_ph", "xem": "chk_chuyentiep"}
NUT_CAM = ("btnActionChuyenXuLy", "btnActionChuyenHangLoat", "btnLuuYKien")  # khi tìm nút "Chuyển xử lý" mở hộp chuyển: loại các nút này
# Từ 1.7.0, khi người dùng BẬT "Tự chuyển trên QLVB khi duyệt" và bấm Duyệt, công cụ bấm đúng một nút: #btnActionChuyenXuLy
# nhãn "Chuyển" trong hộp chuyển (gọi chuyentiepClick('0')), chỉ sau khi đã kiểm tra người nhận và ý kiến khớp quyết định.
# Không bao giờ bấm "Chuyển đồng thời" (btnActionChuyenHangLoat), "Lưu ý kiến" (btnLuuYKien) hay nút nào khác.
NUT_GUI_JS = r"""(hop) => { const md = document.querySelector(hop); if (!md) return [];
  return [...md.querySelectorAll('#btnActionChuyenXuLy')].filter(b => (b.offsetWidth || b.offsetHeight) && (b.textContent || '').trim() === 'Chuyển'
    && /^\s*chuyentiepClick\(\s*['"]?0['"]?\s*\)\s*;?\s*$/.test(b.getAttribute('onclick') || '')).map((b, i) => i); }"""
BAM_GUI_JS = r"""(hop) => { const md = document.querySelector(hop);
  const b = [...md.querySelectorAll('#btnActionChuyenXuLy')].filter(b => (b.offsetWidth || b.offsetHeight) && (b.textContent || '').trim() === 'Chuyển'
    && /^\s*chuyentiepClick\(\s*['"]?0['"]?\s*\)\s*;?\s*$/.test(b.getAttribute('onclick') || ''));
  if (b.length !== 1) return false; b[0].click(); return true; }"""
NGHE_KQ_JS = r"""() => { window.__tlcv_kq = null; window.__tlcv_toast = [];
  if (window.cb_chuyentiepVanBan && !window.cb_chuyentiepVanBan.__tlcv) { const g = window.cb_chuyentiepVanBan;
    window.cb_chuyentiepVanBan = function (d, ...a) { window.__tlcv_kq = String(d); return g.apply(this, [d, ...a]); }; window.cb_chuyentiepVanBan.__tlcv = 1; }
  if (window.toastr && !window.toastr.__tlcv) { for (const k of ['success', 'error', 'warning', 'info']) { const g = window.toastr[k];
    if (g) window.toastr[k] = function (m, ...a) { window.__tlcv_toast.push(k + ': ' + m); return g.apply(this, [m, ...a]); }; } window.toastr.__tlcv = 1; }
  return true; }"""
CHAN_MANG_JS = r"""() => { const dem = () => { window.__tlcv_bi_chan = (window.__tlcv_bi_chan || 0) + 1; };
  XMLHttpRequest.prototype.send = function () { dem(); }; window.fetch = function () { dem(); return new Promise(() => {}); };
  if (window.DataRemoting) window.DataRemoting.getValue = function () { dem(); };
  if (window.jQuery) { jQuery.ajax = function () { dem(); return {done(){return this}, fail(){return this}, always(){return this}}; }; jQuery.post = jQuery.get = jQuery.ajax; }
  return true; }"""
CHAN_JS = r"""() => { const chan = n => { window[n] = function () { window.__tlcv_bi_chan = (window.__tlcv_bi_chan || 0) + 1; }; };
  ["chuyentiepClick", "chuyenLanhDaoAction", "saveDonViByGroupChuyenTiep", "saveCaNhanByGroupChuyenTiep", "chuyenVBBCSClick", "addHoSo", "addHoSoDLOption", "duyetGiaHan",
   "onChoiceUserUnit", "vbden_editBanHanh", "addThem", "addHoSoLsn", "addHoSoDLLsn", "ganHoSo", "ganHoSoDl", "vbden_traLaiVanBan", "ketthucVanBan_dsvb", "createCongViec",
   "danhDauVanBan", "danhDauAllVanBan", "inPhieuTrinh"].forEach(chan); return true; }"""
NGUOI_NHAN_JS = r"""(hop) => {
  const md = document.querySelector(hop); if (!md) return [];
  const sach = t => (t || "").replace(/\s+/g, " ").trim();
  const bo_lap = t => { const m = /^(.+?) \1( .*)?$/.exec(t); return m ? m[1] + (m[2] || "") : t; };
  return [...md.querySelectorAll('input[name="rdo_chuyentiep"]')].map(i => {
    const l = i.id && md.querySelector(`label[for="${CSS.escape(i.id)}"]`);
    let t = sach(l ? l.textContent : (i.closest("tr, li, label") || i.parentElement).textContent);
    return {id: i.value, nhan: bo_lap(t).slice(0, 120)};
  }).filter(x => x.id);
}"""
DA_CHON_JS = r"""(hop) => { const md = document.querySelector(hop); const g = n => [...md.querySelectorAll(`input[name="${n}"]:checked`)].map(i => i.value);
  return {chu_tri: g("rdo_chuyentiep"), phoi_hop: g("chk_chuyentiep_ph"), xem: g("chk_chuyentiep"), y_kien: (md.querySelector("#txtCommentChuyenTiep") || {}).value || ""}; }"""


def _dong_cua_bam(pg, bam, bam_ham):
    """Chỉ số dòng (trong các dòng dữ liệu) của văn bản có mã băm `bam`, lật trang nếu cần."""
    def tim():
        kq = pg.evaluate(DOC_QLVB_JS)
        if not kq:
            return None, None
        _, dong = thanh_dong(kq["td"], kq["dong"])
        for i, d in enumerate(dong):
            if bam_ham(d) == bam:
                return i, kq
        return None, kq
    i, kq = tim()
    if i is None and pg.query_selector("#selectPageRec"):
        lon = max((int(x) for x in pg.eval_on_selector("#selectPageRec", "s => [...s.options].map(o => o.value)") if str(x).isdigit()), default=0)
        if lon and str(lon) != pg.eval_on_selector("#selectPageRec", "s => s.value"):
            pg.select_option("#selectPageRec", str(lon))
            kq = _cho(pg, pg.main_frame, kq) if kq else kq
            i, kq = tim()
    n = 2
    while i is None and kq and n <= min(kq.get("trang_cuoi", 1), 40):
        a = [x for x in pg.query_selector_all("ul.pagination a") if (x.text_content() or "").strip() == str(n)]
        if not a:
            break
        a[0].click()
        kq = _cho(pg, pg.main_frame, kq)
        i, kq = tim()
        n += 1
    return i


def dien_san(bam, bam_ham, chu_tri="", phoi_hop=(), xem=(), y_kien="", chan=False, gui=False):
    """Mở hộp chuyển xử lý của văn bản trên thẻ điền sẵn, chọn người nhận, ghi ý kiến, rồi DỪNG.
    Người dùng tự xem lại và tự bấm Chuyển. chan=True: vô hiệu hóa hàm gửi (chỉ để kiểm thử)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise LoiKetNoi("thieu_playwright", "Máy chưa cài Playwright. Mở PowerShell gõ: pip install playwright")
    with sync_playwright() as p:
        try:
            tr = p.chromium.connect_over_cdp(CDP, timeout=8000)
        except Exception:
            raise LoiKetNoi("chua_mo_chrome", "Cửa sổ Chrome của công cụ đang đóng.")
        pg, moi = _the_ten(tr, TEN_DIEN)
        if not moi:
            try:
                dang_mo = pg.evaluate(f"(() => {{ const m = document.querySelector('{HOP}'); return !!(m && (m.offsetWidth || m.offsetHeight)); }})()")
            except Exception:
                dang_mo = False
            if dang_mo:
                pg.bring_to_front()
                raise LoiKetNoi("dang_mo_hop", "Hộp chuyển của văn bản trước vẫn đang mở ở thẻ Điền sẵn. Bấm Chuyển hoặc đóng hộp đó trước.")
        mo_danh_sach_moi(pg, TEN_DIEN)
        i = _dong_cua_bam(pg, bam, bam_ham)
        if i is None:
            raise LoiKetNoi("khong_con", "Văn bản không còn trong danh sách chờ xử lý trên QLVB (có thể đã được chuyển).")
        if chan:
            pg.evaluate(CHAN_JS)
        o = pg.evaluate_handle("""(i) => { const b = document.querySelector('table#dt_basic'); const h = b.tHead.rows[b.tHead.rows.length-1];
            return [...b.tBodies].flatMap(t => [...t.rows]).filter(r => r !== h && r.cells.length > 3)[i].cells[2]; }""", i).as_element()
        o.scroll_into_view_if_needed()
        o.click()
        try:
            pg.wait_for_function("""() => [...document.querySelectorAll('button')].some(b => (b.offsetWidth || b.offsetHeight)
                && b.textContent.trim() === 'Chuyển xử lý' && (b.getAttribute('onclick') || '').trim().startsWith('chuyenTiepVanBanV2'))""", timeout=15000)
        except Exception:
            raise LoiKetNoi("khong_ro_nut", "Không thấy nút Chuyển xử lý của văn bản (tài khoản có thể không có quyền chuyển văn bản này).")
        if chan:
            pg.evaluate(CHAN_JS)
        nut = [b for b in pg.query_selector_all("button") if b.is_visible() and (b.text_content() or "").strip() == "Chuyển xử lý"
               and (b.get_attribute("onclick") or "").strip().startswith("chuyenTiepVanBanV2") and (b.get_attribute("id") or "") not in NUT_CAM]
        if len(nut) != 1:
            raise LoiKetNoi("khong_ro_nut", "Không xác định chắc nút Chuyển xử lý. Công cụ dừng để an toàn.")
        nut[0].click()
        try:
            pg.wait_for_function(f"""() => {{ const m = document.querySelector('{HOP}'); return m && (m.offsetWidth || m.offsetHeight)
                && m.querySelectorAll('input[name="rdo_chuyentiep"]').length > 0; }}""", timeout=20000)
        except Exception:
            raise LoiKetNoi("khong_mo_hop", "Hộp chuyển xử lý không mở hoặc chưa tải danh sách người nhận.")
        pg.wait_for_timeout(800)
        nguoi_nhan = pg.evaluate(NGUOI_NHAN_JS, HOP)
        hop = pg.query_selector(HOP)
        khong_thay = []

        def chon(nhom, gia_tri):
            for el in hop.query_selector_all(f'input[name="{NHOM_CHON[nhom]}"]'):
                if el.get_attribute("value") == gia_tri:
                    if not el.is_checked():
                        el.check()
                    return True
            khong_thay.append(gia_tri)
            return False
        if chu_tri:
            chon("chu_tri", chu_tri)
        for v in phoi_hop:
            if v != chu_tri:
                chon("phoi_hop", v)
        for v in xem:
            chon("xem", v)
        if y_kien:
            pg.fill(f"{HOP} #txtCommentChuyenTiep", y_kien)
        da_chon = pg.evaluate(DA_CHON_JS, HOP)
        gui_kq = None
        if gui:
            gui_kq = _bam_chuyen(pg, chan, chu_tri, phoi_hop, xem, y_kien, da_chon, khong_thay)
        bi_chan = pg.evaluate("window.__tlcv_bi_chan || 0") if chan else 0
        if not chan and not (gui_kq and gui_kq["ok"]):
            pg.bring_to_front()
        # Không gọi tr.close(): chưa chuyển được thì để nguyên hộp cho người dùng xem và tự bấm Chuyển.
    return dict(nguoi_nhan=nguoi_nhan, da_chon=da_chon, khong_thay=khong_thay, bi_chan=bi_chan, gui=gui_kq)


def _bam_chuyen(pg, chan, chu_tri, phoi_hop, xem, y_kien, da_chon, khong_thay):
    """Kiểm tra hộp chuyển khớp đúng quyết định rồi mới bấm nút Chuyển; đọc kết quả QLVB trả về.
    chan=True (kiểm thử): chặn mọi yêu cầu mạng ngay trước khi bấm, nên không có gì được gửi đi."""
    def dung(ly_do):
        return dict(ok=False, ly_do=ly_do)
    if not chu_tri:
        return dung("Chưa gắn người nhận QLVB cho đơn vị chủ trì.")
    if khong_thay:
        return dung("Có người nhận đã gắn nhưng không còn trong hộp chuyển của tài khoản này.")
    if da_chon["chu_tri"] != [chu_tri]:
        return dung("Ô xử lý chính trong hộp chuyển không khớp quyết định.")
    if sorted(da_chon["phoi_hop"]) != sorted(set(v for v in phoi_hop if v != chu_tri)) or sorted(da_chon["xem"]) != sorted(set(xem)):
        return dung("Danh sách phối hợp hoặc xem để biết trong hộp chuyển không khớp quyết định.")
    if " ".join((y_kien or "").split()) != " ".join((da_chon["y_kien"] or "").split()):
        return dung("Ý kiến chuyển trong hộp không khớp.")
    try:
        if pg.evaluate("String(window.state_xulychinh) === '1' || String(window.is_multi_xlc) === 'true'"):
            return dung("Tài khoản này dùng chế độ nhiều người xử lý chính; công cụ chưa hỗ trợ, cần chuyển tay.")
    except Exception:
        pass
    if len(pg.evaluate(NUT_GUI_JS, HOP)) != 1:
        return dung("Không xác định chắc nút Chuyển trong hộp; công cụ dừng để an toàn.")
    pg.evaluate(NGHE_KQ_JS)
    if chan:
        pg.evaluate(CHAN_MANG_JS)
        truoc = pg.evaluate("window.__tlcv_bi_chan || 0")
    if not pg.evaluate(BAM_GUI_JS, HOP):
        return dung("Không bấm được nút Chuyển.")
    if chan:
        pg.wait_for_timeout(1500)
        return dict(ok=False, thu=True, ly_do="Chế độ kiểm thử: đã bấm đúng nút Chuyển, yêu cầu gửi bị chặn, không có gì được chuyển.",
                    bi_chan=pg.evaluate("window.__tlcv_bi_chan || 0") - truoc)
    for _ in range(120):  # chờ QLVB trả lời, tối đa 30 giây
        kq = pg.evaluate("window.__tlcv_kq")
        if kq is not None:
            toast = pg.evaluate("window.__tlcv_toast || []")
            if kq == "TRUE":
                return dict(ok=True, ly_do="QLVB báo: Thực hiện thành công.")
            return dung("QLVB không nhận: " + ("; ".join(t.split(": ", 1)[-1] for t in toast) or kq[:200]))
        pg.wait_for_timeout(250)
    toast = pg.evaluate("window.__tlcv_toast || []")
    return dung("Chưa nhận được trả lời của QLVB sau 30 giây" + (": " + "; ".join(toast) if toast else "") + ". Kiểm tra lại trên QLVB.")


O_CHI_TIET_JS = """(i) => { const b = document.querySelector('table#dt_basic'); const h = b.tHead.rows[b.tHead.rows.length-1];
    return [...b.tBodies].flatMap(t => [...t.rows]).filter(r => r !== h && r.cells.length > 3)[i].cells[2]; }"""
LAY_PDF_JS = r"""async () => { const A = window.PDFViewerApplication; if (!A) return {loi: 'khong_xem'};
  for (let i = 0; i < 120 && !A.pdfDocument; i++) await new Promise(r => setTimeout(r, 250));
  if (!A.pdfDocument) return {loi: 'khong_tai'};
  const d = await A.pdfDocument.getData(); if (d.length > 40e6) return {loi: 'qua_lon'};
  let s = ''; for (let i = 0; i < d.length; i += 0x8000) s += String.fromCharCode.apply(null, d.subarray(i, i + 0x8000));
  return {b64: btoa(s)}; }"""


def _khung_xem(pg):
    for f in pg.frames:
        if "viewer.jsp" in (f.url or ""):
            return f
    return None


def lay_noi_dung(can, bam_ham, moi_tep, giay=300):
    """Lấy tệp văn bản chính (PDF đang hiện trong khung xem của QLVB) của các văn bản có mã băm trong `can`,
    trên thẻ đọc riêng của công cụ. Chỉ bấm ô mở chi tiết văn bản, như khi bạn bấm xem; không bấm Chuyển, Lưu ý kiến,
    Trả lại hay nút nào khác. Mỗi văn bản lấy xong gọi moi_tep(bam, du_lieu_pdf hoặc None, ly_do). Trả về số văn bản đã thử."""
    import base64
    import time
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise LoiKetNoi("thieu_playwright", "Máy chưa cài Playwright.")
    het, con, da = time.time() + giay, set(can), 0
    with sync_playwright() as p:
        try:
            tr = p.chromium.connect_over_cdp(CDP, timeout=8000)
        except Exception:
            raise LoiKetNoi("chua_mo_chrome", "Cửa sổ Chrome của công cụ đang đóng.")
        pg, moi = _the_ten(tr, TEN_THE)
        if moi or not _co_bang(pg):
            mo_danh_sach_moi(pg, TEN_THE)
        trang = 1
        while con and time.time() < het:
            kq = pg.evaluate(DOC_QLVB_JS)
            if not kq:
                break
            _, dong = thanh_dong(kq["td"], kq["dong"])
            for i, d in enumerate(dong):
                b = bam_ham(d)
                if b not in con or time.time() > het:
                    continue
                con.discard(b)
                da += 1
                f0 = _khung_xem(pg)
                url0 = f0.url if f0 else None
                bam_duoc = False
                for _ in range(4):  # bảng có thể đang vẽ lại: lấy lại ô rồi bấm
                    try:
                        o = pg.evaluate_handle(O_CHI_TIET_JS, i).as_element()
                        o.scroll_into_view_if_needed(timeout=5000)
                        o.click(timeout=5000)
                        bam_duoc = True
                        break
                    except Exception:
                        pg.wait_for_timeout(800)
                if not bam_duoc:
                    moi_tep(b, None, "khong_mo")
                    continue
                f = None
                for _ in range(60):  # chờ khung xem tải tệp của văn bản này (tối đa 15 giây)
                    x = _khung_xem(pg)
                    if x and x.url != url0:
                        f = x
                        break
                    pg.wait_for_timeout(250)
                if not f:
                    moi_tep(b, None, "khong_tep")
                    continue
                try:
                    r = f.evaluate(LAY_PDF_JS)
                except Exception:
                    r = {"loi": "khong_tai"}
                moi_tep(b, base64.b64decode(r["b64"]) if r.get("b64") else None, r.get("loi", ""))
            trang += 1
            if not con or trang > min(kq.get("trang_cuoi", 1), 40):
                break
            nut = [a for a in pg.query_selector_all("ul.pagination a") if (a.text_content() or "").strip() == str(trang)]
            if not nut:
                break
            nut[0].click()
            _cho(pg, pg.main_frame, kq)
        if trang > 1:  # để lại danh sách ở trang 1
            nut = [a for a in pg.query_selector_all("ul.pagination a") if (a.text_content() or "").strip() == "1"]
            if nut:
                nut[0].click()
    return da


def dong_the_dien():
    """Đóng thẻ điền sẵn (dùng sau khi kiểm thử ở chế độ chặn gửi)."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        tr = p.chromium.connect_over_cdp(CDP, timeout=8000)
        pg, _ = _the_ten(tr, TEN_DIEN, tao=False)
        if pg:
            pg.close()


# ---------------- Đối chiếu: văn bản biến khỏi danh sách chờ đã đi đâu ----------------
MUC_DOI_CHIEU = {"tra_lai": "Văn bản đến trả lại", "da_xu_ly": "Văn bản đến đã xử lý"}


def _bam_menu(pg, nhan):
    """Bấm mục menu có đúng nhãn (bỏ số đếm trong ngoặc). Mục con có thể đang thu gọn nên bấm bằng JS."""
    for a in pg.query_selector_all("a"):
        if re.sub(r"\s+", " ", re.sub(r"\(\d+\)", " ", a.text_content() or "")).strip() == nhan:
            if a.is_visible():
                a.click()
            else:
                pg.evaluate("e => e.click()", a)
            return True
    return False


def _dong_doi_chieu(td, dong):
    """Mỗi dòng: các ô có tiêu đề 'Số ký hiệu' và 'Trích yếu' (danh sách đã xử lý có hai cột Trích yếu), đã bỏ dấu."""
    i_so = [i for i, t in enumerate(td) if xu_ly.bo_dau(t) in ("so ky hieu", "so/ky hieu", "so, ky hieu")]
    i_ty = [i for i, t in enumerate(td) if xu_ly.bo_dau(t).startswith("trich yeu")]
    ra = []
    for h in dong:
        so = [xu_ly.bo_dau(h[i]).replace(" ", "") for i in i_so if i < len(h) and h[i].strip()]
        ty = [xu_ly.bo_dau(h[i]) for i in i_ty if i < len(h) and h[i].strip()]
        if so or ty:
            ra.append(dict(so=so, ty=ty))
    return ra


def doc_muc(ma, toi_da_trang=6):
    """Đọc danh sách 'Văn bản đến trả lại' hoặc 'Văn bản đến đã xử lý' (tối đa toi_da_trang trang, 50 dòng một trang)
    trên thẻ đọc của công cụ. Chỉ điều hướng danh sách, không mở hay chuyển văn bản nào.
    Trả về (các dòng rút gọn để so khớp, số trang đã đọc, số trang có)."""
    gia = os.environ.get("TLCV_HTML_GIA_" + ma.upper())
    if gia:  # kiểm thử
        td, du_lieu, _ = chon_tot_nhat([(os.path.basename(gia), open(gia, encoding="utf-8").read())])
        return _dong_doi_chieu(td or [], du_lieu or []), 1, 1
    if os.environ.get("TLCV_HTML_GIA"):
        raise LoiKetNoi("khong_doi_chieu", "Kiểm thử: không có trang giả cho mục " + MUC_DOI_CHIEU[ma] + ".")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        try:
            tr = p.chromium.connect_over_cdp(CDP, timeout=8000)
        except Exception:
            raise LoiKetNoi("chua_mo_chrome", "Cửa sổ Chrome của công cụ đang đóng.")
        pg = the_cong_cu(tr)
        pg.goto(TRANG_QLVB, wait_until="domcontentloaded", timeout=30000)
        try:
            pg.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        if pg.evaluate("window.name") != TEN_THE:
            pg.evaluate(f"window.name = '{TEN_THE}'")
        if _dang_nhap(pg):
            raise LoiKetNoi("can_dang_nhap", "QLVB đang chờ đăng nhập.")
        if not _bam_menu(pg, MUC_DOI_CHIEU[ma]):
            raise LoiKetNoi("khong_thay_muc", f"Không thấy mục {MUC_DOI_CHIEU[ma]} trên QLVB.")
        kq, fr_bang = None, None
        for _ in range(40):  # chờ bảng của mục mới hiện (có thể trống)
            pg.wait_for_timeout(250)
            for fr in pg.frames:
                try:
                    k = fr.evaluate(DOC_QLVB_JS)
                except Exception:
                    continue
                if k and any(xu_ly.bo_dau(t) == "trich yeu" for t in k["td"]) and not any(xu_ly.bo_dau(t) == "phong ban nhan hoac nguoi nhan" for t in k["td"]):
                    kq, fr_bang = k, fr
            if kq:
                break
        if not kq:
            raise LoiKetNoi("khong_thay_ds", f"Không đọc được danh sách {MUC_DOI_CHIEU[ma]}.")
        if not kq["dong"]:
            return [], 0, 0
        td, dong, cuoi = doc_qlvb(pg, fr_bang, kq, toi_da_trang)
        return _dong_doi_chieu(td, dong), min(cuoi, toi_da_trang), cuoi


def khop_doi_chieu(so_ky_hieu, trich_yeu, cac_dong):
    """Văn bản có trong danh sách không: trùng số ký hiệu và trích yếu trùng (hoặc là phần đầu của nhau, ít nhất 40 ký tự)."""
    so = xu_ly.bo_dau(so_ky_hieu or "").replace(" ", "")
    ty = xu_ly.bo_dau(trich_yeu or "")
    if not ty:
        return False
    def giong(a, b):
        if a == b:
            return True
        n = min(len(a), len(b))
        return n >= 40 and a[:n] == b[:n]
    for d in cac_dong:
        if so and d["so"] and so not in d["so"]:
            continue  # có số ký hiệu ở cả hai bên thì phải trùng; thiếu một bên thì chỉ so trích yếu
        if any(giong(ty, x) for x in d["ty"]):
            return True
    return False


def lay_danh_sach():
    """Trả về (các dòng đã ghép cột, thông tin gồm 'tong' là số trên menu). TLCV_HTML_GIA: đọc trang giả để kiểm thử."""
    gia = os.environ.get("TLCV_HTML_GIA")
    if gia:
        with open(gia, encoding="utf-8", errors="ignore") as f:
            html = f.read()
        m = re.search(r"Văn bản đến chờ xử lý \((\d+)\)", html)
        bang, cac_trang, tong = None, [(os.path.basename(gia), html)], (int(m.group(1)) if m else None)
    else:
        bang, cac_trang, tong = doc_tu_chrome()
    if tong == 0:
        return [], dict(cot=[], trang=0, tong=0)
    if bang:
        tieu_de, du_lieu, so_trang = bang["td"], bang["dong"], bang["trang"]
    else:
        tieu_de, du_lieu, _ = chon_tot_nhat(cac_trang)
        so_trang = 1
    if not tieu_de:
        raise LoiKetNoi("khong_thay_ds", "Không tìm thấy danh sách văn bản đến trên QLVB. Có thể QLVB đã đổi giao diện.")
    cot, dong = thanh_dong(tieu_de, du_lieu)
    if "trich_yeu" not in cot or khop_tieu_de(tieu_de)[1] < 2:
        raise LoiKetNoi("khong_thay_ds", "Trang đang mở không phải danh sách văn bản đến.")
    return dong, dict(cot=list(cot), trang=so_trang, tong=tong)


THAM_DO_JS = r"""
() => {
  const bd = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/[đĐ]/g,"d").toLowerCase().replace(/\s+/g," ").trim();
  const NHAN = %s;
  const hinh = t => { t = t.replace(/\s+/g," ").trim(); if (!t) return ""; if (t.length > 40) return "chữ(" + t.length + ")";
    return t.replace(/[0-9]+/g,"9").replace(/[^\s0-9\/.:,;()\-–]+/g,"a").replace(/a(\s+a)+/g, m => "a×" + m.split(/\s+/).length); };
  const ten = e => e.tagName.toLowerCase() + (e.id ? "#" + e.id : "") + [...e.classList].slice(0,3).map(c => "." + c).join("");
  const la = e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
  const ra = {bang: [], nhan: [], lap: []};
  document.querySelectorAll("table").forEach((t, i) => {
    const rows = [...t.rows]; if (rows.length < 10) return;
    const mau = rows.slice(0, 3).map(r => [...r.cells].map(c => [c, ...c.querySelectorAll("*")].filter(la).slice(0, 14)
       .map(e => { let duong = [], x = e; while (x && x !== c) { duong.unshift(ten(x)); x = x.parentElement; } return (duong.join(" > ") || "(ô)") + " = " + hinh([...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(" ")); })));
    ra.bang.push({i, chon: ten(t), dong: rows.length, cha: t.parentElement ? ten(t.parentElement) : "", mau});
  });
  document.querySelectorAll("th,td,div,span,label,a,b,strong").forEach(e => { const t = (e.innerText || "").trim(); if (t.length && t.length <= 30 && la(e) && NHAN.some(x => bd(t) === x || bd(t).startsWith(x + " ") || bd(t) === x + ":")) ra.nhan.push(ten(e) + " = " + t); });
  document.querySelectorAll("*").forEach(e => { const k = [...e.children]; if (k.length < 10) return; const sig = ten(k[0]).replace(/#.*?(?=\.|$)/, ""); const n = k.filter(x => ten(x).replace(/#.*?(?=\.|$)/, "") === sig).length; if (n >= 10) ra.lap.push(ten(e) + " : " + n + " × " + sig); });
  ra.nhan = [...new Set(ra.nhan)].slice(0, 40); ra.lap = [...new Set(ra.lap)].slice(0, 25);
  return ra;
}
"""


def tham_do():
    """Bố cục bên trong danh sách, KHÔNG in nội dung: chữ được thay bằng hình dạng (số -> 9, chữ -> a)."""
    from playwright.sync_api import sync_playwright
    nhan = sorted({x for v in COT.values() for x in v} | {"stt", "ngay den", "so den", "nguoi ky", "trang thai", "do khan"})
    js = THAM_DO_JS % json.dumps(nhan)
    with sync_playwright() as p:
        tr = p.chromium.connect_over_cdp(CDP, timeout=8000)
        for c in tr.contexts:
            for pg in c.pages:
                if MIEN not in (pg.url or ""):
                    continue
                for fr in pg.frames:
                    try:
                        kq = fr.evaluate(js)
                    except Exception as e:
                        print("Khung", urlparse(fr.url).path, "lỗi:", type(e).__name__)
                        continue
                    print(f"=== Khung {urlparse(fr.url).path}")
                    for b in kq["bang"]:
                        print(f"Bảng {b['i']} {b['chon']} ({b['dong']} dòng), nằm trong {b['cha']}")
                        for j, h in enumerate(b["mau"]):
                            print(f"  dòng {j}:")
                            for k, o in enumerate(h):
                                for x in o:
                                    print(f"     ô {k}: {x}")
                    print("Nhãn tên cột tìm thấy:", *(kq["nhan"] or ["(không có)"]), sep="\n   ")
                    print("Khối lặp lại >= 10 lần:", *(kq["lap"] or ["(không có)"]), sep="\n   ")


def cau_truc(cac_trang):
    """In cấu trúc bảng, KHÔNG in nội dung ô: chỉ tên cột của dòng tiêu đề, số dòng, số cột."""
    for nhan, html in cac_trang:
        b = BangHTML(); b.feed(html)
        hang_div = len(re.findall(r'role="row"', html))
        print(f"Khung {nhan}: {len(b.bang)} bảng" + (f", {hang_div} hàng dạng role=row" if hang_div else ""))
        for i, t in enumerate(b.bang):
            rong = max((len(h) for h in t), default=0)
            td = max(t[:3], key=lambda h: khop_tieu_de(h)[1]) if t else []
            diem = khop_tieu_de(td)[1] if td else 0
            nhan_cot = " | ".join(td) if diem >= 2 and all(len(o) <= 40 for o in td) else "(không in: không giống dòng tên cột)"
            print(f"   bảng {i}: {len(t)} dòng, {rong} cột, khớp {diem} tên cột quen. Tiêu đề: {nhan_cot}")


def chon_tot_nhat(cac_trang):
    tot = (None, None, -1, 0)
    for _, html in cac_trang:
        td, dl, diem = chon_bang(html or "")
        if td and (diem, len(dl)) > (tot[2], tot[3]):
            tot = (td, dl, diem, len(dl))
    return tot[0], tot[1], max(tot[2], 0)


def main():
    ap = argparse.ArgumentParser(description="Lấy danh sách văn bản đến từ QLVB vào Trợ lý công văn (dùng khi cần kiểm tra; bình thường công cụ tự lấy).")
    ap.add_argument("--tu-html", metavar="TEP", help="Đọc từ tệp .html đã lưu thay vì từ Chrome.")
    ap.add_argument("--xem-thu", action="store_true", help="In 5 dòng đầu đọc được (có nội dung), không nạp.")
    ap.add_argument("--tham-do", action="store_true", help="Xem bố cục bên trong danh sách (không in nội dung).")
    ap.add_argument("--cau-truc", action="store_true", help="Chỉ in cột nhận ra và số dòng, không in nội dung, không nạp.")
    a = ap.parse_args()
    if a.tham_do:
        return tham_do()
    if a.tu_html:
        os.environ["TLCV_HTML_GIA"] = a.tu_html
    try:
        dong, tt = lay_danh_sach()
    except LoiKetNoi as e:
        sys.exit(str(e))
    print(f"Đọc {len(dong)} dòng qua {tt['trang']} trang. Cột nhận ra: {', '.join(tt['cot'])}")
    if a.cau_truc:
        trong = sum(1 for d in dong if len(d.get("trich_yeu", "")) < 5)
        lap = sum(1 for d in dong if len(d.get("trich_yeu", "")) > 40 and d["trich_yeu"][:30] in d["trich_yeu"][30:])
        print(f"Dòng thiếu trích yếu: {trong}. Trích yếu bị lặp chữ: {lap}. Có cột độ mật: {'có' if 'do_mat' in tt['cot'] else 'không'}.")
        return
    if a.xem_thu:
        for d in dong[:5]:
            print("  ", d)
        return
    nap(dong)


if __name__ == "__main__":
    main()
