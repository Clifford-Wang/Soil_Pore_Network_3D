#!/usr/bin/env python3
"""Compare two PNM v2 conduit models with Raeini's public Bentheimer200 regression data.
The reference is a PNFLOW calculation, NOT an independent experiment. Both methods
use the same 200^3 input image but different network extraction and flow physics.
"""
from pathlib import Path
from urllib.request import urlretrieve
import gzip, json, subprocess, hashlib, numpy as np
from openpyxl import load_workbook
root=Path("bent200_comparison");root.mkdir(exist_ok=True)
source="https://raw.githubusercontent.com/aliraeini/pnm/main/"
raw=root/"Bentheimer200.raw.gz"
urlretrieve(source+"tests/data/Bentheimer200.raw.gz",raw)
with gzip.open(raw,"rb") as f:
    vol=np.frombuffer(f.read(),dtype=np.uint8)
assert vol.size==200**3 and set(np.unique(vol))=={0,255}
pore_count=int(np.count_nonzero(vol==0));assert pore_count==1550250
txt=root/"Bentheimer200.txt"
if not txt.exists():
    with txt.open("w") as f:
        for i in range(0,vol.size,40000):
            block=vol[i:i+40000]
            f.write("\n".join(np.where(block==0,"0","1").tolist())+"\n")
references={}
for type in ("ww","ow"):
    path=root/f"Bent200{type}_summary.txt"
    urlretrieve(source+f"tests/ref/Bent200{type}_summary.txt",path)
    reference={}
    for line in path.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):continue
        key,v,tol=[x.strip() for x in line.split("|")]
        reference[key]={"value":float(v),"relative_tolerance":float(tol)}
    references[type]=reference

result={"data_source":source+"tests/data/Bentheimer200.raw.gz",
        "model":"SoilPoreNetworkCUDA_v2: host numerical engine; segmented vs old conduit",
        "reference":"aliraeini/pnm Bent200ww PNFLOW 12-run regression average",
        "source_pores":pore_count,"source_porosity":pore_count/200**3,
        "image_sha256":hashlib.sha256(raw.read_bytes()).hexdigest(),
        "reference_ww":{k:references["ww"][k] for k in (
          "Permeability (m2)","Swirr (end of drainage)","Sor (end of imbibition)",
          "drn Pc(Sw=0.9)","drn Pc(Sw=0.7)","drn Pc(Sw=0.15)",
          "imb Pc(Sw=0.4)","imb Pc(Sw=0.75)")},
        "comparisons":[]}
ref=references["ww"]
def table(ws):
    rows=ws.iter_rows(values_only=True)
    header=next(rows)
    return [dict(zip(header,r)) for r in rows if r and r[0] is not None]

def interp_pc_by_saturation(points,target):
    # This is not a unique inverse if the model plateau is discontinuous.
    # Report interpolation as diagnostic only.
    pts=sorted((float(r["water_saturation"]),float(r["Pc_Pa"])) for r in points)
    uniq={}
    for sw,pc in pts:uniq.setdefault(sw,[]).append(pc)
    x=np.array(sorted(uniq))
    y=np.array([np.median(uniq[a]) for a in x])
    if target<x.min() or target>x.max():return None
    return float(np.interp(target,x,y))

for method in ("legacy","segmented"):
    out=root/f"Bentheimer200_{method}.xlsx"
    exe=Path("bent200_comparison/pnm_bench_compare").resolve()
    p=subprocess.run([str(exe),str(txt.resolve()),str(out.resolve()),"200",method],
                     capture_output=True,text=True,timeout=3300)
    print("[EXEC]",method,p.returncode,p.stdout[-1200:],p.stderr[-2000:],flush=True)
    if p.returncode:raise RuntimeError(f"PNM {method} failed")
    wb=load_workbook(out,read_only=True,data_only=True)
    for alg in ("W","M"):
        summary=table(wb[f"Summary_{alg}"])[0]
        diag=table(wb[f"Directions_{alg}"])
        z=next(d for d in diag if str(d.get("axis")).lower()=="z")
        drainage=table(wb[f"Pc_Kr_{alg}"])
        imbib=table(wb[f"Imbibition_PistonOnly_{alg}"])
        k=float(z["K_abs_m2"])
        throats=table(wb[f"Throats_{alg}"])
        la=np.array([float(r.get("pore_segment_a_m") or 0.0) for r in throats])
        lb=np.array([float(r.get("pore_segment_b_m") or 0.0) for r in throats])
        throat_length=np.array([float(r.get("effective_length_m") or 0.0) for r in throats])
        print("[SEGMENT GEOMETRY]",method,alg,"throats",len(throats),
              "positive_A",int(np.count_nonzero(la>0)),"positive_B",int(np.count_nonzero(lb>0)),
              "max_A",float(la.max(initial=0)),"max_B",float(lb.max(initial=0)),
              "max_throat_length",float(throat_length.max(initial=0)),flush=True)
        sor=1-float(imbib[-1]["water_saturation"])
        swirr=float(drainage[-1]["water_saturation"])
        item={
          "network_extractor":alg,
          "hydraulic_model":method,
          "n_pores":int(float(summary["pore_count"])),
          "n_throats":int(float(summary["throat_count"])),
          "K_m2":k,
          "nonzero_pore_segment_a_count":int(np.count_nonzero(la>0)),
          "nonzero_pore_segment_b_count":int(np.count_nonzero(lb>0)),
          "max_pore_segment_a_m":float(la.max(initial=0)),
          "max_pore_segment_b_m":float(lb.max(initial=0)),
          "K_ref_m2":ref["Permeability (m2)"]["value"],
          "K_ratio_to_pnflow":k/ref["Permeability (m2)"]["value"],
          "K_relative_error_pct":100*(k/ref["Permeability (m2)"]["value"]-1),
          "Swirr":swirr,
          "Swirr_reference":ref["Swirr (end of drainage)"]["value"],
          "Sor":sor,
          "Sor_reference":ref["Sor (end of imbibition)"]["value"],
          "n_drainage_points":len(drainage),"n_imbibition_points":len(imbib),
          "PC_drainage_by_Sw":{},
          "PC_imbibition_by_Sw":{},
        }
        for sat in (0.9,0.7,0.15):
            item["PC_drainage_by_Sw"][str(sat)]=interp_pc_by_saturation(drainage,sat)
        for sat in (0.4,0.75):
            item["PC_imbibition_by_Sw"][str(sat)]=interp_pc_by_saturation(imbib,sat)
        result["comparisons"].append(item)
        print("[PNM COMPARE]",json.dumps(item),flush=True)
    wb.close()
(root/"pnm_v2_vs_raeini.json").write_text(json.dumps(result,indent=2,ensure_ascii=False))
print("[BENCHMARK FINISHED] The comparison is against reference PNFLOW model, not physical experiment.",flush=True)
