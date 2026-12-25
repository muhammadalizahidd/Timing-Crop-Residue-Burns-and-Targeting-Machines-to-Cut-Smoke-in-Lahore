"""Compare modelled smoke at Lahore (observed fires x K) with measured daily PM2.5."""
import numpy as np, pandas as pd, glob, json
from scipy.stats import spearmanr, pearsonr
D=pd.read_csv("data/districts.csv"); f=pd.read_csv("data/fires.csv"); f=f[f.type==0]
p=pd.concat(pd.read_csv(x) for x in glob.glob("data/pm25/*.csv")); p=p[(p.parameter=="pm25")&(p.value>0)]
p["day"]=p.datetime.str[:10]; g=p.groupby("day").value.agg(["mean","count"]); pm=g[g["count"]>=18]["mean"]
W=np.array([.10,.25,.40,.25])           # assumed diurnal split of burning (varied in sensitivity tests)
out={}; allx=[]
for y in (2023,2024):
    z=np.load(f"data/K_{y}.npz"); A=z["A"]; days=pd.date_range(f"{y}-10-01",periods=74).strftime("%Y-%m-%d")
    E=np.zeros((len(D),74)); idx={(r.country,r.district):i for i,r in D.iterrows()}; di={d:i for i,d in enumerate(days)}
    for c,d,a in zip(f.country,f.district,f.acq_date):
        if (c,d) in idx and a in di: E[idx[c,d],di[a]]+=1
    # exposure arriving on release day (lag 0-12 h) and following days
    s=np.zeros(76); lag=[0,1,1,2]
    lagday=np.array([[0,0,1,1],[0,1,1,2],[0,1,1,2],[0,1,1,2]])
    pk=np.array([r.country=="PAK" for _,r in D.iterrows()]); sp=0; si=0
    for sl in range(4):
        for b in range(4):
            q=(E*A[:,:,sl,b]*W[sl]); sp+=q[pk].sum(); si+=q[~pk].sum()
            for t in range(74): s[t+lagday[sl,b]]+=q[:,t].sum()
    m=json.load(open(f"data/era5/{y}_44.json")); 
    pt=min(m,key=lambda r:abs(r["latitude"]-31.5)+abs(r["longitude"]-74.5))["hourly"]
    vent=(np.array(pt["wind_speed_100m"])*np.array(pt["boundary_layer_height"])).reshape(-1,24).mean(1)[:74]
    x=pd.DataFrame({"smoke":s[:74],"fires":E.sum(0),"invvent":1/vent,"trend":np.arange(74)},index=days).join(pm.rename("pm")).dropna(); x["year"]=y; allx.append(x)
    r={k:[round(float(v),3) for v in (*spearmanr(x[k],x.pm),pearsonr(x[k],x.pm)[0])] for k in("smoke","fires","invvent")}
    def r2(c):
        X=np.column_stack([np.ones(len(x))]+[x[k]/x[k].std() for k in c]); b=np.linalg.lstsq(X,x.pm,rcond=None)[0]; e=x.pm-X@b; return round(float(1-(e**2).sum()/((x.pm-x.pm.mean())**2).sum()),3)
    out[y]=dict(n=len(x),spearman_p_pearson=r,R2_vent=r2(["invvent"]),R2_vent_smoke=r2(["invvent","smoke"]),R2_vent_fires=r2(["invvent","fires"]),pak_share_of_smoke=round(float(sp/(sp+si)),3),pak_share_of_fires=round(float(E[pk].sum()/E.sum()),3),mean_pm=round(float(x.pm.mean()),1))
pd.concat(allx).to_csv("results/validation_daily.csv"); json.dump(out,open("results/validation.json","w"),indent=1); print(json.dumps(out,indent=1))
