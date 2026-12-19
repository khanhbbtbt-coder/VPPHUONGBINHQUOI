"""Kiểm thử máy chủ qua HTTP, dữ liệu tạm, công văn giả."""
import http.client,io,json,os,re,shutil,subprocess,sys,tempfile,time
from urllib.parse import quote
import docx,openpyxl
sys.stdout.reconfigure(encoding="utf-8")
g=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); t=tempfile.mkdtemp(); shutil.copy(g+"/cau_hinh/don_vi_phuong.json",t+"/dv.json")
TD='<tr><th>STT</th><th>Số ký hiệu</th><th>Ngày văn bản</th><th>Đơn vị ban hành</th><th>Trích yếu</th><th>Hạn xử lý</th><th>Độ khẩn</th></tr>'; A='<tr><td>1</td><td>55/STP-HCTP</td><td>16/12/2026</td><td>Sở Tư pháp</td><td>Về việc chấn chỉnh công tác đăng ký hộ tịch, chứng thực</td><td></td><td>Thường</td></tr>'; B='<tr><td>2</td><td>56/SYT-NVY</td><td>16/12/2026</td><td>Sở Y tế</td><td>Về việc tăng cường phòng, chống dịch bệnh sốt xuất huyết</td><td>30/12/2026</td><td>Khẩn</td></tr>'
def viet_gia(hs,tong): open(t+"/gia.html","w",encoding="utf-8").write(f'<a>Văn bản đến chờ xử lý ({tong})</a><table>{TD}'+"".join(hs)+'</table>')
viet_gia([A,B],2)
json.dump({"ho_so":"phuong"},open(t+"/tl.json","w"))
p=subprocess.Popen([sys.executable,g+"/may_chu.py","--khong-mo"],env={**os.environ,"TLCV_DU_LIEU":t,"TLCV_CAU_HINH":t+"/dv.json","TLCV_CONG":"8799","PYTHONUTF8":"1","TLCV_HTML_GIA":t+"/gia.html","TLCV_GIA_CHUYEN":"ok","TLCV_THIET_LAP":t+"/tl.json"},stdout=subprocess.DEVNULL)
def goi(m,d,b=None,h={},host="127.0.0.1:8799"):
    c=http.client.HTTPConnection("127.0.0.1",8799,timeout=60); c.request(m,d,b,{"Host":host,**h}); r=c.getresponse(); return r.status,r.read()
loi=0
def kt(ten,dk):
    global loi; loi+=not dk; print("ĐẠT " if dk else "HỎNG",ten)
def tep(*dong):
    d=docx.Document(); [d.add_paragraph(x) for x in dong]; b=io.BytesIO(); d.save(b); return b.getvalue()
try:
    for _ in range(50):
        try: s,b=goi("GET","/"); break
        except OSError: time.sleep(.1)
    K={"X-Khoa":re.search(r'KHOA="([^"]+)"',b.decode()).group(1)}
    J=lambda d,x:(lambda r:(r[0],json.loads(r[1])))(goi("POST",d,json.dumps(x).encode(),K))
    ds=lambda:json.loads(goi("GET","/api/ds",h=K)[1])["ds"]
    kt("thiếu khóa thì từ chối",goi("GET","/api/ds")[0]==403)
    kt("sai Host thì từ chối",goi("GET","/",host="evil.example")[0]==403)
    cv=tep("ỦY BAN NHÂN DÂN THÀNH PHỐ HỒ CHÍ MINH","SỞ NỘI VỤ","Số: 1234/SNV-TĐKT","V/v xét khen thưởng năm 2026","Thành phố Hồ Chí Minh, ngày 10 tháng 12 năm 2026","Kính gửi: Ủy ban nhân dân các phường, xã, đặc khu.","Căn cứ Luật Thi đua, khen thưởng ngày 15 tháng 6 năm 2022;","Sở Nội vụ đề nghị Ủy ban nhân dân các phường báo cáo kết quả về Sở trước ngày 25 tháng 12 năm 2026.")
    U=lambda ten,b:(lambda r:(r[0],json.loads(r[1])))(goi("POST","/api/tep",b,{**K,"X-Ten-Tep":quote(ten)}))
    s,r=U("../../cv thử.docx",cv); c=ds()[0]
    kt("đọc số, ngày, hạn, nơi gửi",s==200 and (c["so"],c["ky_hieu"],c["ngay"],c["han"],c["co_quan"])==("1234","SNV-TĐKT","2026-12-10","2026-12-25","SỞ NỘI VỤ"))
    kt("đề xuất P. VHXH",c["dx"]["chu_tri"]=="VHXH" and c["dx"]["muc"]=="ro"); kt("tên tệp không thoát thư mục",c["ten_tep"]=="cv thử.docx" and len(os.listdir(t+"/tep"))==1)
    kt("thả lại cùng tệp không tạo bản mới",U("khac.docx",cv)[1].get("trung") and len(ds())==1 and len(os.listdir(t+"/tep"))==1)
    s,r=U("m.docx",tep("UBND THÀNH PHỐ","TỐI MẬT","Số: 1/BC","V/v nội dung kín"))
    kt("văn bản có dấu mật: không lưu gì",r=={"mat":True} and len(ds())==1 and len(os.listdir(t+"/tep"))==1)
    s,r=U("n.docx",tep("Số: 5/CV-ĐU","V/v tăng cường bảo vệ bí mật nhà nước","Kính gửi: các đơn vị")); kt("văn bản chỉ nhắc bí mật nhà nước vẫn nhận",s==200 and "id" in r)
    kt("tệp hỏng báo lỗi, không để lại rác",U("x.pdf",b"khong phai pdf")[0]==400 and len(os.listdir(t+"/tep"))==2); kt("đuôi lạ bị từ chối",U("x.exe",b"MZ")[0]==400)
    s,r=J("/api/bang",{"dong":[{"so_ky_hieu":"77/SXD-TTr","trich_yeu":"=HYPERLINK(1) kiểm tra trật tự xây dựng","han":"30/12/2026"},{"trich_yeu":"Nội dung kín","do_mat":"Mật"},{"trich_yeu":"Phổ biến kế hoạch tháng","do_mat":"Thường"},{"trich_yeu":""},{"so_ky_hieu":"8/PC","trich_yeu":"Chuyển đơn khiếu nại của công dân về bồi thường"}]})
    kt("dán danh sách: loại mật, bỏ dòng trống",r=={"moi":3,"trung":0,"mat":1,"bo":1})
    d=next(x for x in ds() if x["don_thu"]); kt("đơn thư: Văn phòng, luôn cần xem",d["dx"]["chu_tri"]=="VP" and d["dx"]["muc"]=="xem")
    kt("duyệt thiếu đơn vị bị từ chối",J("/api/duyet",{"ds":[{"id":1,"chu_tri":""}]})[0]==400)
    L=ds(); x=next(y for y in L if "trật tự" in y["trich_yeu"]); kt("duyệt",J("/api/duyet",{"ds":[{"id":x["id"],"chu_tri":"KTHTDT","phoi_hop":["CA"],"han":"2026-12-30","y_kien":"ok"}]})[0]==200)
    ty="Đăng ký tham gia chương trình bình chọn công trình tiêu biểu quý "
    J("/api/bang",{"dong":[{"trich_yeu":ty+"I"}]}); a=ds()[-1]; J("/api/duyet",{"ds":[{"id":a["id"],"chu_tri":"CUDVC"}]}); J("/api/bang",{"dong":[{"trich_yeu":ty+"II"}]})
    kt("học từ quyết định trước",a["dx"]["muc"]=="thieu" and ds()[-1]["dx"]["chu_tri"]=="CUDVC")
    wb=openpyxl.load_workbook(io.BytesIO(goi("GET","/api/xuat",h=K)[1])); w=wb.active; tk=wb["Thống kê"] if "Thống kê" in wb.sheetnames else None
    kt("Excel có trang Thống kê theo đơn vị, có dòng tổng",tk is not None and tk.cell(1,1).value=="Đơn vị" and tk.cell(tk.max_row,1).value=="Tổng" and tk.cell(tk.max_row,2).value==w.max_row-1); o=[c for r in w.iter_rows() for c in r if str(c.value).startswith("=HYP")]
    kt("Excel: đủ dòng, không chạy công thức lạ",w.max_row==3 and o and o[0].data_type=="s")
    J("/api/trang-thai",{"ids":[1],"trang_thai":"xoa"}); kt("xóa thì xóa cả tệp sao",len(os.listdir(t+"/tep"))==1)
    dv=json.loads(goi("GET","/api/ds",h=K)[1])["don_vi"]; dv[5]["linh_vuc"][0]["tu_khoa"].append("phổ biến kế hoạch tháng"); dv[5]["da_xac_nhan"]=True; dv[5]["ten"]="Đổi tên"; J("/api/don-vi",{"don_vi":dv})
    e=json.load(open(t+"/dv.json",encoding="utf-8"))["don_vi"][5]; kt("sửa từ khóa: lưu, chấm lại, không đổi tên đơn vị",e["da_xac_nhan"] and e["ten"]!="Đổi tên" and any(y["dx"]["chu_tri"]=="CUDVC" and y["trich_yeu"].startswith("Phổ biến") for y in ds()))
    trc=len(ds()); kt("bấm Lấy văn bản mới thì bắt đầu lấy",J("/api/keo",{})[1]["bat_dau"])
    for _ in range(50):
        k=json.loads(goi("GET","/api/keo",h=K)[1])
        if k["lan"]>=1 and not k["dang_chay"]: break
        time.sleep(.2)
    kt("tự lấy: đọc trang, thêm đúng 2 văn bản",k["loai"]=="ok" and k["moi"]==2 and len(ds())==trc+2)
    kt("tự lấy: văn bản khẩn được nhận",any(x["khan"]=="KHẨN" and x["ky_hieu"]=="SYT-NVY" for x in ds()))
    J("/api/keo",{}); time.sleep(1.5); k=json.loads(goi("GET","/api/keo",h=K)[1]); kt("lấy lại không trùng",k["moi"]==0 and len(ds())==trc+2)
    def keo():
        n0=json.loads(goi("GET","/api/keo",h=K)[1])["lan"]; J("/api/keo",{})
        for _ in range(50):
            k=json.loads(goi("GET","/api/keo",h=K)[1])
            if k["lan"]>n0 and not k["dang_chay"]: return k
            time.sleep(.2)
    tim=lambda kh:next(x for x in ds() if x["ky_hieu"]==kh)
    a_=tim("STP-HCTP"); J("/api/duyet",{"ds":[{"id":a_["id"],"chu_tri":"VP"}]})
    viet_gia([B],1); k=keo()
    kt("đã duyệt mà biến khỏi danh sách chờ: tự đánh dấu đã chuyển",tim("STP-HCTP")["trang_thai"]=="xong" and tim("STP-HCTP")["qd"].get("tu_dong_xong") and "đã được chuyển" in k["thong_diep"])
    viet_gia([A],1); keo()
    kt("chưa duyệt mà biến khỏi danh sách: xếp vào xử lý ngoài công cụ",tim("SYT-NVY")["trang_thai"]=="ngoai")
    kt("văn bản đã chuyển không bị kéo ngược về",tim("STP-HCTP")["trang_thai"]=="xong")
    viet_gia([A,B],2); keo()
    kt("bị trả lại, quay về danh sách: chờ duyệt lại",tim("SYT-NVY")["trang_thai"]=="cho")
    viet_gia([A],5); k=keo()
    kt("đọc thiếu so với số trên menu: không đối chiếu",tim("SYT-NVY")["trang_thai"]=="cho" and "Chưa đối chiếu" in k["thong_diep"])
    viet_gia([],0); k=keo()
    kt("danh sách chờ trống: đọc được, không báo lỗi",k["loai"]=="ok" and tim("SYT-NVY")["trang_thai"]=="ngoai")
    kt("văn bản dán tay không bị đối chiếu",all(x["trang_thai"]!="ngoai" for x in ds() if x["nguon"]=="bang"))
    for i,ty in enumerate(["Đề nghị phối hợp chương trình mùa xuân","Về việc lịch sinh hoạt định kỳ quý","Thông tin kết quả bình chọn"]):
        J("/api/bang",{"dong":[{"trich_yeu":ty,"co_quan":"Hội Thử Nghiệm Thành phố","so_ky_hieu":f"{i}/HTN"}]}); J("/api/duyet",{"ds":[{"id":ds()[-1]["id"],"chu_tri":"CUDVC"}]})
    J("/api/bang",{"dong":[{"trich_yeu":"Về việc gửi tài liệu tham khảo","co_quan":"Hội Thử Nghiệm Thành phố","so_ky_hieu":"9/HTN"}]}); x=ds()[-1]
    kt("học theo nơi gửi: 3 lần giao cùng đơn vị thì đề xuất đơn vị đó",x["dx"]["chu_tri"]=="CUDVC" and any(l["linh_vuc"]=="Nơi gửi" for b in x["dx"]["bang"] for l in b["ly_do"]))
    kt("cài đặt: đổi chu kỳ tự lấy",J("/api/thiet-lap",{"chu_ky_phut":15})[0]==200 and json.loads(goi("GET","/api/thiet-lap",h=K)[1])["chu_ky_phut"]==15)
    kt("cài đặt: không đụng thư mục Khởi động khi kiểm thử",J("/api/thiet-lap",{"khoi_dong_cung_may":True})[0]==400)
    cho_=next(x for x in ds() if x["trang_thai"]=="cho")
    kt("điền sẵn: văn bản chưa duyệt bị từ chối",J("/api/dien-san",{"id":cho_["id"]})[0]==400)
    kt("điền sẵn: không bao giờ chạm QLVB khi kiểm thử",J("/api/dien-san",{"id":tim("STP-HCTP")["id"]})[0]==400 and not json.loads(goi("GET","/api/dien-san",h=K)[1])["dang_chay"])
    dvs=json.loads(goi("GET","/api/ds",h=K)[1])["don_vi"]; dvs[0]["nhan_qlvb"]="U123"; J("/api/don-vi",{"don_vi":dvs})
    kt("gắn người nhận QLVB cho đơn vị được lưu",json.load(open(t+"/dv.json",encoding="utf-8"))["don_vi"][0].get("nhan_qlvb")=="U123")
    kt("danh sách người nhận có trong dữ liệu trả về",json.loads(goi("GET","/api/ds",h=K)[1])["nguoi_nhan"]==[])
    viet_gia([A,B],2); keo(); x=tim("SYT-NVY")
    r=J("/api/duyet",{"ds":[{"id":x["id"],"chu_tri":"VP","y_kien":"Thử"}]})
    kt("chưa bật tự chuyển: duyệt chỉ lưu quyết định",r[0]==200 and "xep_chuyen" not in r[1] and tim("SYT-NVY")["trang_thai"]=="duyet")
    J("/api/trang-thai",{"ids":[x["id"]],"trang_thai":"cho"})
    kt("bật tự chuyển trên QLVB khi duyệt",J("/api/thiet-lap",{"tu_chuyen":True})[0]==200 and json.loads(goi("GET","/api/thiet-lap",h=K)[1])["tu_chuyen"])
    def cho_chuyen(i):
        for _ in range(60):
            y=next(z for z in ds() if z["id"]==i)
            if ((y["qd"] or {}).get("chuyen") or {}).get("tt") in ("xong","loi"): return y
            time.sleep(.2)
        return y
    r=J("/api/duyet",{"ds":[{"id":x["id"],"chu_tri":"VP","y_kien":"Thử"}]}); y=cho_chuyen(x["id"])
    kt("đã bật: duyệt xong tự chuyển trên QLVB (giả), đánh dấu đã chuyển",r[1].get("xep_chuyen")==1 and y["trang_thai"]=="xong" and y["qd"]["chuyen"]["tt"]=="xong" and bool(y["qd"].get("tu_dong_chuyen")))
    kt("trạng thái hàng chuyển đọc được",json.loads(goi("GET","/api/chuyen",h=K)[1])["hang"]==0)
    J("/api/trang-thai",{"ids":[x["id"]],"trang_thai":"cho"})
    J("/api/duyet",{"ds":[{"id":x["id"],"chu_tri":"KTHTDT"}]}); y=cho_chuyen(x["id"])
    kt("đơn vị chưa gắn người nhận QLVB: không chuyển, báo rõ",y["trang_thai"]=="duyet" and y["qd"]["chuyen"]["tt"]=="loi" and "chưa gắn người nhận" in y["qd"]["chuyen"]["tb"])
    x2=next(z for z in ds() if z["nguon"]=="bang" and z["trang_thai"]=="cho")
    kt("văn bản không lấy từ QLVB không được xếp chuyển",J("/api/duyet",{"ds":[{"id":x2["id"],"chu_tri":"VP"}]})[1].get("xep_chuyen")==0)
    kt("chuyển một văn bản bằng nút riêng",J("/api/chuyen",{"id":x2["id"]})[1].get("xep_chuyen")==0)
    J("/api/thiet-lap",{"tu_chuyen":False})
    kt("đổi hồ sơ ghi vào thiết lập",J("/api/ho-so",{"ho_so":"ban"})[0]==200 and json.load(open(t+"/tl.json"))["ho_so"]=="ban")
    kt("hồ sơ lạ bị từ chối",J("/api/ho-so",{"ho_so":"x"})[0]==400)
    kt("tắt công cụ cần khóa phiên",goi("POST","/api/tat",b"{}")[0]==403 and p.poll() is None)
    kt("nút Tắt công cụ: trả lời rồi thoát hẳn",J("/api/tat",{})[0]==200 and p.wait(timeout=10)==0)
finally:
    p.terminate(); p.wait(); shutil.rmtree(t,ignore_errors=True)
print("Số mục hỏng:",loi); sys.exit(bool(loi))
