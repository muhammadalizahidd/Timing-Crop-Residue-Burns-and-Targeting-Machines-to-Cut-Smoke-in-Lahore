"""Lahore district population density (WorldPop 2020, 1 km) and the list of modelled districts."""
import sys, json, zipfile, io
import numpy as np, pandas as pd
from shapely.geometry import shape
from shapely import contains_xy
z=zipfile.ZipFile(sys.argv[1]); d=pd.read_csv(io.BytesIO(z.read(z.namelist()[0]))); d.columns=["lon","lat","v"]
d=d[d.lat.between(31.0,32.0)&d.lon.between(73.8,74.9)]
g=[shape(f["geometry"]) for f in json.load(open("data/geo/PAK.geojson",encoding="utf8"))["features"] if f["properties"]["shapeName"]=="Lahore"][0]
d=d[contains_xy(g,d.lon.values,d.lat.values)]
s=1/120; la=np.arange(d.lat.min()-20*s,d.lat.max()+20.5*s,s); lo=np.arange(d.lon.min()-20*s,d.lon.max()+20.5*s,s)
R=np.zeros((len(la),len(lo))); R[np.round((d.lat-la[0])/s).astype(int),np.round((d.lon-lo[0])/s).astype(int)]=d.v/1e6
cell=(s*111320)**2*np.cos(np.radians(31.5)); tot=R.sum()*cell
np.savez("data/lahore_pop.npz",rho=R,lat=la,lon=lo,total=tot); print("Lahore population",round(tot/1e6,2),"M")
f=pd.read_csv("data/fires.csv"); f=f[f.type==0]
c=f.groupby(["country","district"]).size().rename("fires").reset_index()
punjab_in="Sangrur Bathinda Firozpur Moga Fazilka Mansa Barnala Patiala|Tarn Taran|Ludhiana Faridkot Muktsar Amritsar Jalandhar Kapurthala|Fatehgarh Sahib|Gurdaspur|Shahid Bhagat Singh Nagar|Rupnagar Hoshiarpur Pathankot"
names=set(["Tarn Taran","Fatehgarh Sahib","Shahid Bhagat Singh Nagar"]+[w for p in punjab_in.split("|") if p not in("Tarn Taran","Fatehgarh Sahib","Shahid Bhagat Singh Nagar") for w in p.split()])
bh=["Bhakkar","Layyah","Leiah","Mianwali","Muzaffargarh"]
c=c[((c.country=="PAK")&(c.fires>=100)&~c.district.isin(bh))|((c.country=="IND")&c.district.isin(names)&(c.fires>=50))]
c.sort_values(["country","fires"],ascending=False).to_csv("data/districts.csv",index=False); print(c.groupby("country").agg(n=("district","size"),fires=("fires","sum"))); print(c[c.country=="PAK"].district.tolist())
