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
sys.path.insert(0,g); import dang_nhap
MK="Thu-kiem-9x7q"  # mật khẩu thử, chỉ dùng trong thư mục tạm của kiểm thử
dang_nhap.TaiKhoan(t+"/tk.json",t+"/phien_thu.json").ghi("admin",MK)
TDL='<tr><th>STT</th><th>Số ký hiệu</th><th>Trích yếu</th><th>Lý do</th></tr>'
def viet_muc(ten,hs): open(t+f"/{ten}.html","w",encoding="utf-8").write(f'<table>{TDL}'+"".join(hs)+'</table>')
viet_muc("tra_lai",[]); viet_muc("da_xu_ly",[])
p=subprocess.Popen([sys.executable,g+"/may_chu.py","--khong-mo"],env={**os.environ,"TLCV_DU_LIEU":t,"TLCV_CAU_HINH":t+"/dv.json","TLCV_CONG":"8799","PYTHONUTF8":"1","TLCV_HTML_GIA":t+"/gia.html","TLCV_GIA_CHUYEN":"ok","TLCV_THIET_LAP":t+"/tl.json",
  "TLCV_TAI_KHOAN":t+"/tk.json","TLCV_HTML_GIA_TRA_LAI":t+"/tra_lai.html","TLCV_HTML_GIA_DA_XU_LY":t+"/da_xu_ly.html"},stdout=subprocess.DEVNULL)
TIEU={}
def goi(m,d,b=None,h={},host="127.0.0.1:8799"):
    c=http.client.HTTPConnection("127.0.0.1",8799,timeout=60); c.request(m,d,b,{"Host":host,**h}); r=c.getresponse(); TIEU.clear(); TIEU.update(r.getheaders()); return r.status,r.read()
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
    kt("chưa đăng nhập: trang đầu là màn đăng nhập có ảnh nền và tác giả",'id="form"' in b.decode() and "__NEN__" not in b.decode() and "data:image/jpeg;base64," in b.decode() and "Lê Duy Khánh" in b.decode() and 'id="chuong"' not in b.decode())
    kt("chưa đăng nhập: API bị chặn (401)",goi("GET","/api/ds",h=K)[0]==401 and goi("POST","/api/duyet",b"{}",K)[0]==401)
    s_,b_=goi("POST","/api/dang-nhap",json.dumps({"ten":"admin","mat_khau":"sai"}).encode(),K); kt("sai mật khẩu bị từ chối, không cấp phiên",s_==400 and "Set-Cookie" not in TIEU)
    kt("đăng nhập cần khóa phiên của trang",goi("POST","/api/dang-nhap",json.dumps({"ten":"admin","mat_khau":MK}).encode())[0]==403)
    s_,b_=goi("POST","/api/dang-nhap",json.dumps({"ten":"Admin ","mat_khau":MK}).encode(),K); ck=TIEU.get("Set-Cookie","")
    kt("đăng nhập đúng: cấp phiên HttpOnly, SameSite=Strict",s_==200 and ck.startswith("tlcv_phien=") and "HttpOnly" in ck and "SameSite=Strict" in ck)
    K["Cookie"]=ck.split(";")[0]
    kt("đã đăng nhập: vào giao diện chính, có tác giả ở chân trang",'id="chuong"' in goi("GET","/",h=K)[1].decode() and "Phát triển bởi Lê Duy Khánh" in goi("GET","/",h=K)[1].decode())
    kt("phiên lưu dạng băm, không lưu mã phiên",os.path.exists(t+"/phien.json") and K["Cookie"].split("=",1)[1] not in open(t+"/phien.json").read())
    J=lambda d,x:(lambda r:(r[0],json.loads(r[1])))(goi("POST",d,json.dumps(x).encode(),K))
    ds=lambda:json.loads(goi("GET","/api/ds",h=K)[1])["ds"]
    p2=subprocess.Popen([sys.executable,g+"/may_chu.py","--khong-mo"],env={**os.environ,"TLCV_DU_LIEU":t,"TLCV_CAU_HINH":t+"/dv.json","TLCV_CONG":"8799","PYTHONUTF8":"1","TLCV_THIET_LAP":t+"/tl.json","TLCV_TAI_KHOAN":t+"/tk.json"},stdout=subprocess.DEVNULL)
    try: ma2=p2.wait(timeout=30)
    except subprocess.TimeoutExpired: p2.kill(); ma2=None
    kt("mở thêm bản thứ hai khi đang chạy: bản đó tự thoát, không nghe chung cổng",ma2==0)
    kt("thiếu khóa thì từ chối",goi("GET","/api/ds",h={"Cookie":K["Cookie"]})[0]==403)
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
    viet_gia([A],1); k_ve=keo()
    kt("chưa duyệt mà biến khỏi danh sách: xếp vào xử lý ngoài công cụ",tim("SYT-NVY")["trang_thai"]=="ngoai")
    kt("đã chuyển rồi quay lại danh sách chờ: bị trả về, chờ duyệt lại, giữ quyết định cũ",tim("STP-HCTP")["trang_thai"]=="cho" and tim("STP-HCTP")["bi_tra_ve"] and tim("STP-HCTP")["qd_truoc"]["chu_tri"]=="VP" and "bị trả về" in k_ve["thong_diep"])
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
    # ---- số ký hiệu: cột Số đến đứng trước không còn bị lấy nhầm ----
    open(t+"/gia.html","w",encoding="utf-8").write('<a>Văn bản đến chờ xử lý (1)</a><table><tr><th>STT</th><th>Số đến</th><th>Số ký hiệu</th><th>Ngày văn bản</th><th>Đơn vị ban hành</th><th>Trích yếu</th></tr>'
      '<tr><td>1</td><td>4321</td><td>61/SNV-TĐKT</td><td>17/12/2026</td><td>Sở Nội vụ</td><td>Về việc hướng dẫn quy trình xét tặng danh hiệu thi đua năm 2026</td></tr></table>')
    keo(); f=next(x for x in ds() if x.get("so_den")=="4321")
    kt("bảng có cột Số đến trước Số ký hiệu: lấy đúng số ký hiệu",(f["so"],f["ky_hieu"],f["so_ky_hieu"])==("61","SNV-TĐKT","61/SNV-TĐKT"))
    n0=len(ds()); keo(); kt("lấy lại bảng đó không sinh văn bản trùng",len(ds())==n0)
    # ---- đối chiếu: văn bản rời danh sách chờ đi đâu ----
    def hang(i,so_,ty): return f'<tr><td>{i}</td><td>{so_}</td><td>17/12/2026</td><td>Sở Giáo dục</td><td>{ty}</td><td></td><td>Thường</td></tr>'
    TY={"C":"Về việc tổ chức hội thi giáo viên dạy giỏi cấp thành phố năm học 2026 - 2027","D":"Về việc đề nghị cung cấp số liệu cơ sở vật chất trường học trên địa bàn phường","E":"Về việc mời dự hội nghị tổng kết công tác giáo dục năm 2026 tại Hội trường Sở"}
    HC={k:hang(i+3,f"{60+i}/SGD-VP",v) for i,(k,v) in enumerate(TY.items())}
    viet_gia([A,B]+list(HC.values()),5); keo()
    for k_,ct in (("C","VHXH"),("D","VHXH"),("E","VP")):
        J("/api/duyet",{"ds":[{"id":next(x for x in ds() if x["trich_yeu"]==TY[k_])["id"],"chu_tri":ct}]})
    viet_muc("tra_lai",[f'<tr><td>1</td><td>61/SGD-VP</td><td>{TY["D"]}</td><td>Sai đơn vị nhận</td></tr>'])
    viet_muc("da_xu_ly",[f'<tr><td>1</td><td>60/SGD-VP</td><td>{TY["C"]}</td><td></td></tr>'])
    viet_gia([A,B],2); k=keo(); vb=lambda k_:next(x for x in ds() if x["trich_yeu"]==TY[k_])
    kt("có trong mục Đã xử lý: xác nhận đã chuyển",vb("C")["trang_thai"]=="xong" and vb("C")["doi_chieu"]["kq"]=="da_xu_ly")
    kt("có trong mục Trả lại: chuyển sang Bị trả lại, thu hồi, có báo",vb("D")["trang_thai"]=="tra_lai" and vb("D")["doi_chieu"]["kq"]=="tra_lai" and "trả lại hoặc thu hồi" in k["thong_diep"])
    kt("không thấy ở đâu: đang tìm, chưa kết luận",vb("E")["trang_thai"]=="xong" and vb("E")["doi_chieu"]["kq"]=="dang_tim")
    keo(); k=keo()
    kt("sau 3 lần không thấy: chưa xác định, có báo có thể bị thu hồi",vb("E")["doi_chieu"]["kq"]=="khong_thay" and "có thể bị thu hồi" in k["thong_diep"])
    n_dc=vb("C")["doi_chieu"]["luc"]; keo(); kt("đã xác nhận thì không đối chiếu lại",vb("C")["doi_chieu"]["luc"]==n_dc)
    wb=openpyxl.load_workbook(io.BytesIO(goi("GET","/api/xuat",h=K)[1])); col=[c_.value for c_ in wb.active["J"]]
    kt("Excel ghi rõ đã xử lý, bị trả lại, chưa xác định",any("Đã xử lý" in str(v) for v in col) and any("trả lại" in str(v) for v in col) and any("Chưa xác định" in str(v) for v in col))
    # ---- độ chính xác đề xuất ----
    T=json.loads(goi("GET","/api/thong-ke",h=K)[1]); L=ds(); q=[x for x in L if x["qd"]]
    dung_=sum(1 for x in q if x["dx"]["chu_tri"] and x["dx"]["chu_tri"]==x["qd"]["chu_tri"])
    kt("thống kê: đếm đúng số văn bản đã duyệt và số đề xuất đúng",T["tong"]["n"]==len(q) and T["tong"]["dung"]==dung_ and T["tong"]["khong_dx"]==sum(1 for x in q if not x["dx"]["chu_tri"]))
    kt("thống kê: lần phải đổi đơn vị có đề xuất khác đã giao",all(x["de_xuat"]!=x["da_giao"] for x in T["sua"]) and len(T["sua"])==min(20,len(q)-dung_-T["tong"]["khong_dx"]))
    kt("thống kê: 8 tuần, tuần này có văn bản",len(T["tuan"])==8 and T["tuan"][-1]["n"]==len(q))
    kt("thống kê theo đơn vị cộng đủ",sum(d_["n"] for d_ in T["theo_dv"])==len(q)-T["tong"]["khong_dx"])
    # ---- logo riêng ----
    from PIL import Image
    b_=io.BytesIO(); Image.new("RGB",(300,200),"red").save(b_,"PNG"); import base64
    kt("đổi logo: nhận ảnh, chuẩn hóa thành PNG vuông",J("/api/logo",{"anh":"data:image/png;base64,"+base64.b64encode(b_.getvalue()).decode()})[0]==200)
    kt("đổi logo: ảnh lạ bị từ chối",J("/api/logo",{"anh":"data:text/html;base64,PGI+"})[0]==400 and J("/api/logo",{"anh":"data:image/png;base64,AAAA"})[0]==400)
    J("/api/logo",{"anh":""})
    # ---- tài khoản ----
    kt("thông tin tài khoản: không lộ mã băm",set(json.loads(goi("GET","/api/tai-khoan",h=K)[1]))=={"ten","mac_dinh","doi_luc"})
    kt("đổi mật khẩu: sai mật khẩu cũ bị từ chối",J("/api/doi-mat-khau",{"cu":"sai","moi":"Moi12345"})[0]==400)
    kt("đổi mật khẩu: mật khẩu yếu bị từ chối",J("/api/doi-mat-khau",{"cu":MK,"moi":"abc"})[0]==400 and J("/api/doi-mat-khau",{"cu":MK,"moi":"chiCoChuThoi"})[0]==400)
    kt("đổi mật khẩu: đúng thì lưu băm mới, phiên hiện tại giữ nguyên",J("/api/doi-mat-khau",{"cu":MK,"moi":"Moi-12345"})[0]==200 and "Moi-12345" not in open(t+"/tk.json",encoding="utf-8").read() and goi("GET","/api/ds",h=K)[0]==200)
    kt("đổi mật khẩu: mật khẩu cũ hết hiệu lực",goi("POST","/api/dang-nhap",json.dumps({"ten":"admin","mat_khau":MK}).encode(),{"X-Khoa":K["X-Khoa"]})[0]==400)
    goi("POST","/api/dang-nhap",json.dumps({"ten":"admin","mat_khau":"Moi-12345"}).encode(),{"X-Khoa":K["X-Khoa"]}); K2={"X-Khoa":K["X-Khoa"],"Cookie":TIEU.get("Set-Cookie","").split(";")[0]}
    kt("đăng xuất: phiên hết hiệu lực",J("/api/dang-xuat",{})[0]==200 and goi("GET","/api/ds",h=K)[0]==401)
    for _ in range(5): goi("POST","/api/dang-nhap",json.dumps({"ten":"admin","mat_khau":"sai"}).encode(),{"X-Khoa":K["X-Khoa"]})
    s_,b_=goi("POST","/api/dang-nhap",json.dumps({"ten":"admin","mat_khau":"Moi-12345"}).encode(),{"X-Khoa":K["X-Khoa"]})
    kt("sai 5 lần liền: tạm khóa, kể cả nhập đúng",s_==400 and "Thử lại sau" in json.loads(b_)["loi"])
    kt("phiên khác vẫn dùng được khi một phiên đăng xuất",goi("GET","/api/ds",h=K2)[0]==200); K.update(K2)
    kt("tắt công cụ cần khóa phiên",goi("POST","/api/tat",b"{}")[0]==403 and p.poll() is None)
    kt("nút Tắt công cụ: trả lời rồi thoát hẳn",J("/api/tat",{})[0]==200 and p.wait(timeout=10)==0)
finally:
    p.terminate(); p.wait(); shutil.rmtree(t,ignore_errors=True)
print("Số mục hỏng:",loi); sys.exit(bool(loi))
