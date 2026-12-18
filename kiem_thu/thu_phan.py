import json,sys,os
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8')
import xu_ly as x
g=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
hs="ban" if "--ban" in sys.argv else "phuong"
dv=json.load(open(g+f"/cau_hinh/don_vi_{hs}.json",encoding="utf-8"))["don_vi"]
dung=0; sai_ro=0; ds=json.load(open(g+("/kiem_thu/bo_mau_ban.json" if hs=="ban" else "/kiem_thu/bo_mau.json"),encoding="utf-8"))
for ty,kh,mong in ds:
    k=x.de_xuat(ty,"",kh,dv); ok=k["chu_tri"]==mong; dung+=ok
    sai_ro+= (not ok and k["muc"]=="ro")
    if not ok or "-v" in sys.argv: print("OK " if ok else "SAI",k["muc"],"ra:",k["chu_tri"] or "-","mong:",mong or "-",k["phoi_hop"],ty[:70])
print(f"đúng {dung}/{len(ds)}; sai mà vẫn báo 'rõ': {sai_ro}")
sys.exit(1 if sai_ro else 0)
