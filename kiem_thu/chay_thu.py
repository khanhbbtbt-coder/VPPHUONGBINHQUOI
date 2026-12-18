"""Chạy công cụ với dữ liệu thử tách riêng (cổng 8790), không đụng dữ liệu thật."""
import os,sys,shutil,tempfile,runpy
g=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
t=os.path.join(tempfile.gettempdir(),"tlcv_thu"); shutil.rmtree(t,ignore_errors=True); os.makedirs(t)
shutil.copy(g+"/cau_hinh/don_vi_phuong.json",t+"/don_vi.json")
os.environ.update(TLCV_DU_LIEU=t,TLCV_CAU_HINH=t+"/don_vi.json",TLCV_CONG="8790")
sys.path.insert(0,g); sys.argv=["may_chu.py","--khong-mo"]; runpy.run_path(g+"/may_chu.py",run_name="__main__")
