#include "pipeline.hpp"
#include <cstdlib>
#include <iostream>
#include <stdexcept>
int main(int argc, char **argv) {
  try {
    if(argc!=4)throw std::runtime_error("usage: pnm_bench volume.txt output.xlsx N");
    const int n=std::stoi(argv[3]);
    pnm::Settings s;
    s.nx=s.ny=s.nz=n;s.voxel_um=3.0035;s.direction="z";
    s.extraction_method="both";s.min_seed_spacing=3;s.min_pore_radius_vox=1;
    s.pc_min=0;s.pc_max=150000;s.pc_step=10000;s.run_drainage=true;
    s.run_relative_perm=true;s.segmented_conduit=true;s.run_imbibition=true;
    s.run_transport=false;s.sigma=0.03;s.theta_deg=30;s.imbibition_contact_angle_deg=0;
    s.enable_gas_trapping=true;
    pnm::run_sample(argv[1],argv[2],s);
    std::cout<<"[BENCHMARK] finished "<<n<<"^3"<<std::endl;
    return 0;
  } catch (const std::exception& ex) {std::cerr<<ex.what()<<std::endl;return 2;}
}
