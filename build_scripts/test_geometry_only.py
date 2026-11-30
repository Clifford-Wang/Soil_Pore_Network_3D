"""Run native Windows geometry EXE on a synthetic volume and validate XLSX scope."""
from pathlib import Path
import subprocess,sys
from openpyxl import load_workbook

exe=Path(sys.argv[1]).resolve()
base=Path.cwd()/"geometry_smoke"
base.mkdir(exist_ok=True)
inputdir=base/"input"
outputdir=base/"output"
inputdir.mkdir(exist_ok=True)
outputdir.mkdir(exist_ok=True)
nx,ny,nz=11,5,5
vox=[1]*(nx*ny*nz)
def pore(x,y,z):
    vox[x+nx*(y+ny*z)]=0
for x in list(range(1,4))+list(range(7,10)):
    for y in range(1,4):
        for z in range(1,4):pore(x,y,z)
for x in range(4,7):pore(x,2,2)
assert vox.count(0)==57
(inputdir/"soil_sample_1.txt").write_text("\n".join(map(str,vox)),encoding="utf-8")
cfg=base/"test_config.txt"
cfg.write_text("\n".join([
    f"input_folder={inputdir}",
    f"output_folder={outputdir}",
    "format=binary_txt","input_order=F","nx=11","ny=5","nz=5",
    "pore_value=0","voxel_um=25","extraction_method=both",
    "min_seed_spacing=2","min_pore_radius_vox=1.0",
])+"\n",encoding="utf-8")
p=subprocess.run([str(exe),str(cfg)],capture_output=True,text=True,timeout=120)
print(p.stdout[-10000:])
print(p.stderr[-3000:])
if p.returncode:
    raise RuntimeError(f"geometry EXE returned {p.returncode}")
out=outputdir/"soil_sample_1.xlsx"
assert out.is_file()
wb=load_workbook(out,read_only=True,data_only=True)
names=wb.sheetnames
print("[XLSX]",names)
for label in ("Pores_W","Throats_W","Directions_W","Summary_W","Checks_W","Pores_M","Throats_M","Directions_M","Summary_M","Checks_M"):
    assert label in names, (label,names)
for sheet in names:
    assert not sheet.startswith(("Pc_Kr","Solute")),sheet
    headers=[str(c.value or "") for c in wb[sheet][1]]
    banned=("K_abs","cylinder_water_g","Pc_entry","D_effective","formation_factor_model","diffusive_tortuosity_proxy","kr_water","kr_air","water_flow","air_flow","permeability_anisotropy")
    for col in headers:
        assert not any(t.lower() in col.lower() for t in banned),(sheet,col)
    if sheet.startswith("Indicators_"):
        for row in wb[sheet].iter_rows(min_row=2,values_only=True):
            if row and row[0]:
                assert not any(s in str(row[0]).lower() for s in ("permeability","diffusivity","formation_factor","solute")),row[0]
for method in ("W","M"):
    header=[c.value for c in wb[f"Summary_{method}"][1]]
    values=[c.value for c in wb[f"Summary_{method}"][2]]
    summary=dict(zip(header,values))
    assert int(summary["pore_voxels"]) == 57,summary
    assert summary["method_status"]=="geometry_topology_only",summary
wb.close()
print("[PASS] 57/57 pore voxels conserved; both extractors produced geometry-only XLSX")
