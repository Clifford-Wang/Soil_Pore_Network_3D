#!/usr/bin/env python3
"""Real segmented Bentheimer sandstone CT: independent voxel reference + PNM v2.
Input: Muljadi (2015), https://doi.org/10.17612/P77P49;
aliraeini/pnm test crop 200^3 licensed by upstream. No synthetic CT is substituted.
"""
from pathlib import Path
from urllib.request import urlretrieve
import gzip, json, subprocess, numpy as np, scipy.ndimage as ndi
from openpyxl import load_workbook
import hashlib, time
root=Path("benchmark_bentheimer");root.mkdir(exist_ok=True)
raw=root/"Bentheimer200.raw.gz"
url="https://raw.githubusercontent.com/aliraeini/pnm/main/tests/data/Bentheimer200.raw.gz"
urlretrieve(url,raw)
data=gzip.open(raw,"rb").read()
assert len(data)==200**3,(len(data),"Unexpected Bentheimer CT shape")
vol=np.frombuffer(data,dtype=np.uint8).reshape(200,200,200)
assert set(np.unique(vol)).issubset({0,255}),np.unique(vol)
source_pores=int(np.count_nonzero(vol==0))
assert abs(source_pores/vol.size-0.1938)<0.005
print("[UPSTREAM] source 200^3",source_pores,"porosity",source_pores/vol.size,flush=True)
runs=[]
# small first, followed by more representative 64-cubed volume.
def choose_spanning_subvolume(n):
  # Search the full authentic 200-cubed CT for a representative z-spanning block.
  # The corner crops are unsuitable because they contain very little pore space.
  stride=16 if n<=96 else 12
  offsets=list(range(0,201-n,stride))
  if offsets[-1]!=200-n:offsets.append(200-n)
  ranked=[]
  for z in offsets:
    for y in offsets:
      for x in offsets:
        count=np.count_nonzero(vol[z:z+n,y:y+n,x:x+n]==0)
        ranked.append((count,z,y,x))
  ranked.sort(reverse=True)
  structure=ndi.generate_binary_structure(3,1)
  for count,z,y,x in ranked[:150]:
    candidate=np.ascontiguousarray(vol[z:z+n,y:y+n,x:x+n])
    mask=candidate==0
    labels,num=ndi.label(mask,structure=structure)
    spanning=set(np.unique(labels[0,:,:])) & set(np.unique(labels[-1,:,:]))
    spanning.discard(0)
    if spanning:
      return candidate,(z,y,x),int(count),len(spanning)
  raise RuntimeError(f"No z-spanning candidate found in Bentheimer200 for size {n}")

for n in (96,128):
  cut,offset,preferred_count,zspan=choose_spanning_subvolume(n)
  print("[SELECTED SPANNING CROP]",n,offset,preferred_count,zspan,flush=True)
  pores=cut==0
  count=int(pores.sum());ratio=float(pores.mean())
  assert count==preferred_count
  structure=ndi.generate_binary_structure(3,1) # 6-neighbour
  cc,ncomp=ndi.label(pores,structure=structure)
  # explicit spanning reference on voxel connectivity, no PNM involved
  span={axis:int(len(set(np.unique(np.take(cc,0,axis=axis))).intersection(
      set(np.unique(np.take(cc,-1,axis=axis))))-{0})>0)
      for axis in range(3)}
  assert span[0]==1,"Selected CT volume must have z-spanning pores"
  input_dir=root/f"input_{n}";input_dir.mkdir(exist_ok=True)
  txt=input_dir/"Bentheimer.txt"
  # Volume is z,y,x and C flatten is x fastest, as source specifies.
  with txt.open("w") as f:
    for v in cut.ravel(order="C"): f.write("0\n" if v==0 else "1\n")
  out=root/f"Bentheimer_{n}_v2.xlsx"
  exe=Path("benchmark_bentheimer/pnm_bench").resolve()
  run=subprocess.run([str(exe),str(txt.resolve()),str(out.resolve()),str(n)],text=True,
                      stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=1100)
  print("[MODEL]",n,run.returncode,run.stdout[-4000:],flush=True)
  if run.returncode!=0:raise RuntimeError(f"v2 model failed on {n}^3 real CT")
  assert out.is_file() and out.stat().st_size>1000
  book=load_workbook(out,read_only=True,data_only=True)
  summary=[]
  for suffix in ("W","M"):
    sheet=book[f"Summary_{suffix}"]
    names=next(sheet.values);values=list(sheet.values)[1]
    d=dict(zip(names,values))
    assert int(float(d["pore_voxels"]))==count,(n,suffix,d["pore_voxels"],count)
    assert abs(float(d["porosity_pct"])-ratio*100)<1e-5
    names_t=next(book[f"Throats_{suffix}"].values)
    for col in ("pore_segment_a_m","pore_segment_b_m","shape_factor_R2_over_4A",
                "throat_to_min_pore_radius_ratio"):
      assert col in names_t,(suffix,col,names_t)
    curve=list(book[f"Imbibition_PistonOnly_{suffix}"].values)
    assert len(curve)>2,(n,suffix,len(curve))
    headers=curve[0];cols={h:i for i,h in enumerate(headers)}
    saturation=[float(r[cols["water_saturation"]]) for r in curve[1:]]
    assert all(-1e-8<=v<=1+1e-8 for v in saturation)
    assert all(saturation[k]>=saturation[k-1]-1e-8 for k in range(1,len(saturation)))
    for row in curve[1:]:
      for key in ("kr_water","kr_air"):
        val=float(row[cols[key]])
        assert np.isfinite(val) and -1e-8<=val<=1+1e-6,(n,suffix,key,val)
    dirs=list(book[f"Directions_{suffix}"].values)
    h=dirs[0]; dirm={row[0]:dict(zip(h,row)) for row in dirs[1:]}
    assert int(float(dirm["z"]["spanning_pores"]))>0,(n,suffix,"lost z spanning")
    assert float(dirm["z"]["K_abs_m2"])>0,(n,suffix,"invalid K")
    summary.append({"extractor":suffix,"pore_voxels":int(float(d["pore_voxels"])),
        "porosity_pct":float(d["porosity_pct"]),"n_pores":int(float(d["pore_count"])),
        "n_throats":int(float(d["throat_count"])),
        "K_z_m2":float(dirm["z"]["K_abs_m2"]),
        "n_imbibition_steps":len(saturation),
        "sw_initial":saturation[0],"sw_final":saturation[-1]})
  book.close()
  result={"image":"Bentheimer200","crop":[n,n,n],"offset_zyx":offset,"voxel_um":3.0035,
      "source_url":url,"source_full_porosity":source_pores/(200**3),
      "source_crop_porosity":ratio,"source_crop_pore_voxels":count,
      "source_6connected_components":int(ncomp),"source_6connected_spanning_zyx":span,
      "upstream_gzip_sha256":hashlib.sha256(raw.read_bytes()).hexdigest(),
      "results":summary}
  runs.append(result)
  print("[PASS REAL CT]",json.dumps(result),flush=True)
Path("bentheimer_real_ct_validation.json").write_text(json.dumps(runs,indent=2))
print("[PASS] Genuine open CT volume and model outputs quantitatively checked, no experimental water-retention claims",flush=True)
