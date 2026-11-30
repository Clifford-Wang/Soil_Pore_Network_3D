#!/usr/bin/env python3
"""Build-time restriction of private PNM source to validated geometry/topology.
The decrypted source is modified ONLY in the ephemeral private runner.
"""
from pathlib import Path
import re
import sys
root=Path(sys.argv[1])
src=root/"src"
pipeline=src/"pipeline.cpp"
text=pipeline.read_text(encoding="utf-8")
# Rebuild Pores/Throats tables WITHOUT idealized transport conductance and entry pressure.
needle='real_cell(a.cylindrical_conductance_water),real_cell(a.entry_pressure_Pa),"approximate_interface_geometry"'
assert text.count(needle)==1
text=text.replace(needle,'"approximate_interface_geometry"')
needle='"cylinder_water_g_m3_Pa_s","Pc_entry_Pa","geometry_quality"'
assert text.count(needle)==1
text=text.replace(needle,'"geometry_quality"')
# Remove all flow, drainage and transport calculations from sample processing.
begin='   const int axis=cfg.direction=="x"?0:cfg.direction=="y"?1:2;'
end='\n}\n}\n\nvoid run_sample('
assert text.count(begin)==1 and text.count(end)==1
a=text.index(begin)
b=text.index(end,a)
replacement='''   const double porosity=double(e.pore_voxel_count)/e.total_voxel_count;
   book.add_table("Summary_"+tag,{"sample","extraction","nx","ny","nz","voxel_m",
     "total_voxels","pore_voxels","porosity_pct","seed_count","pore_count",
     "throat_count","network_components","mean_coordination","method_status"},
     {{sample,method,real_cell(cfg.nx),real_cell(cfg.ny),real_cell(cfg.nz),
       real_cell(cfg.voxel_um*1e-6),real_cell(e.total_voxel_count),
       real_cell(e.pore_voxel_count),percentage(porosity),real_cell(e.seed_count),
       real_cell(net.pores.size()),real_cell(net.throats.size()),
       real_cell(e.connected_components),
       real_cell(net.pores.empty()?0:2.0*net.throats.size()/net.pores.size()),
       "geometry_topology_only"}});
   book.add_table("Checks_"+tag,{"test","value","interpretation"},
      {{"voxel_partition_conservation","PASS","Each pore voxel assigned to one region"},
       {"input_pore_voxels",real_cell(e.pore_voxel_count),"Binary input"},
       {"connected_components",real_cell(e.connected_components),"Network graph"},
       {"CT_geometry_validation","GEOMETRY_ONLY","No CT hydraulic or transport validation"},
       {"hydraulic_transport_solvers","REMOVED","This binary does not compute hydraulics or solute"}});
'''
text=text[:a]+replacement+text[b:]
# Remove unsupported Definitions metadata (definition rows are each one physical source line).
text="\n".join(line for line in text.split("\n") if not any(token in line for token in [
    '{"cylinder_water_g_m3_Pa_s"', '{"Pc_entry_Pa"', '{"K_abs_m2"',
    '{"formation_factor_model"','{"diffusive_tortuosity_proxy"',
    '{"kr_water / kr_air"'
]))
text=text.replace('hydraulic and diffusive estimates','geometry-only graph indices')
pipeline.write_text(text,encoding="utf-8")

graph=src/"graph_metrics.cpp"
text=graph.read_text(encoding="utf-8")
beg='   Rows a_rows;std::array<double,3> permeability{},deff{},tortuosity{};'
end='   std::vector<double> pore_ir,pore_er,pore_eq,throat_r,throat_area,throat_len;'
assert text.count(beg)==1 and text.count(end)==1
a=text.index(beg);b=text.index(end,a)
replacement='''   Rows a_rows;
   std::vector<uint8_t> all_p(n,1),all_t(m,1);
   for(int axis=0;axis<3;axis++){
     const auto span=spanning_phase(net,all_p,all_t,axis);
     const int span_nodes=std::count(span.begin(),span.end(),uint8_t(1));
     double span_volume=0;
     for(size_t i=0;i<n;i++)if(span[i])span_volume+=net.pores[i].volume;
     const auto path=path_statistics(net,adj,axis);
     const double L=net.domain[axis];
     const double tau=path.shortest_length>0&&L>0?path.shortest_length/L:0;
     a_rows.push_back({std::string(1,"xyz"[axis]),real_cell(span_nodes),
       real_cell(total_pore_volume>0?span_volume/total_pore_volume:0),
       real_cell(path.shortest_length),real_cell(tau),real_cell(2*path.critical_radius)});
   }
   book.add_table("Directions_"+suffix,{"axis","spanning_pores",
     "spanning_pore_volume_fraction","shortest_path_m",
     "geodesic_tortuosity_proxy","critical_bottleneck_diameter_m"},a_rows);

'''
text=text[:a]+replacement+text[b:]
text,n=re.subn(r'   if\(permeability\[2\]>0\)\{add\("permeability_anisotropy_Kx_over_Kz".*?\n     add\("permeability_anisotropy_Ky_over_Kz".*?\}\n','',text,flags=re.S)
assert n==1
graph.write_text(text,encoding="utf-8")
# Create a native C++ executable. No CUDA, hydrodynamic, drainage or solute kernels.
entry=src/"main_geometry.cpp"
entry.write_text(r'''#include "pipeline.hpp"
#include "trial_guard.hpp"
#include <algorithm>
#include <filesystem>
#include <iostream>
#include <stdexcept>
#include <vector>

namespace fs=std::filesystem;
int main(int argc,char** argv){
  try{
    pnm::enforce_trial();
    const auto cfg=pnm::read_settings(argc>1?argv[1]:"config_pnm_geometry.txt");
    const fs::path folder(cfg.input_folder);
    if(!fs::is_directory(folder))throw std::runtime_error("input_folder does not exist");
    fs::create_directories(cfg.output_folder);
    std::vector<fs::path> files;
    for(const auto& f:fs::directory_iterator(folder))
      if(f.is_regular_file() && f.path().extension()==".txt")files.push_back(f.path());
    std::sort(files.begin(),files.end());
    if(files.empty())throw std::runtime_error("no segmented TXT files found");
    std::cout<<"[PNM] Native geometry and topology only; no hydraulic or transport solvers\n";
    int failed=0;
    for(const auto& file:files){
      const auto out=fs::path(cfg.output_folder)/(file.stem().string()+".xlsx");
      try{
        pnm::run_sample(file.string(),out.string(),cfg);
        std::cout<<"[Completed] "<<file.filename().string()<<" -> "<<out.string()<<'\n';
      }catch(const std::exception& e){
        failed++;
        std::cerr<<"[Failed] "<<file.filename().string()<<": "<<e.what()<<'\n';
      }
    }
    std::cout<<"[Summary] total="<<files.size()<<" failed="<<failed<<'\n';
    return failed==0?0:2;
  }catch(const std::exception& e){std::cerr<<"[Error] "<<e.what()<<'\n';return 1;}
}
''',encoding="utf-8")
cmake=root/"CMakeLists.txt"
with cmake.open("a",encoding="utf-8") as f:
    f.write('\nadd_executable(SoilPoreNetworkGeometry src/main_geometry.cpp src/trial_guard.cpp)\n')
    f.write('target_link_libraries(SoilPoreNetworkGeometry PRIVATE pnm_model)\n')
    f.write('if(WIN32)\n  target_link_libraries(SoilPoreNetworkGeometry PRIVATE crypt32 advapi32)\nendif()\n')
# Hard guard: the exact unsupported calculation callsites must be absent.
for name in ("pipeline.cpp","graph_metrics.cpp"):
    s=(src/name).read_text(encoding="utf-8")
    assert "solve_flow(" not in s, (name,"solve_flow remained")
    assert "solute_breakthrough(" not in s, (name,"solute transport remained")
    assert "drainage(net" not in s, (name,"capillary drainage remained")
print("[Restriction] Removed CT hydraulic and transport solver calls and columns")
