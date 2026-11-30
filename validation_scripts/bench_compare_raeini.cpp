#include "pipeline.hpp"
#include <iostream>
#include <stdexcept>
#include <string>

int main(int argc,char** argv){
 try{
   if(argc!=5)throw std::runtime_error("usage: pnm_bench input.txt output.xlsx N segmented|legacy");
   const int n=std::stoi(argv[3]);
   if(std::string(argv[4])!="segmented"&&std::string(argv[4])!="legacy")
     throw std::runtime_error("unknown hydraulic model");
   pnm::Settings s;
   s.nx=s.ny=s.nz=n;
   s.voxel_um=3.0035;
   s.direction="z";
   s.extraction_method="both";
   s.min_seed_spacing=3;
   s.min_pore_radius_vox=1;
   // Match Raeini et al. Bent200ww parameters as far as current model permits:
   // PNFLOW input INIT_CONT_ANG=0; EQUIL_CON_ANG=60; gamma=0.03;
   // Water and oil viscosity both 1e-3 Pa.s.
   // Raeini PNFLOW has extra corner films, snapoff, trapping, calc_box 0.1..0.9.
   // This accelerated comparison covers -10,000 to 50,000 Pa only, not complete cycle.
   s.pc_min=-10000;
   s.pc_max= 50000;
   s.pc_step=2500;
   s.sigma=0.03;
   s.theta_deg=0;
   s.imbibition_contact_angle_deg=60;
   s.viscosity_w=0.001;
   s.viscosity_g=0.001;
   s.delta_rho=0;
   s.gravity=0;
   s.segmented_conduit=std::string(argv[4])=="segmented";
   s.run_drainage=true;
   s.run_relative_perm=true;
   s.run_imbibition=true;
   s.enable_gas_trapping=true;
   s.run_transport=false;
   pnm::run_sample(argv[1],argv[2],s);
   std::cout<<"[BENTHEIMER COMPARISON] "<<argv[4]<<" complete"<<std::endl;
   return 0;
 }catch(const std::exception& e){std::cerr<<"[BENTHEIMER ERROR] "<<e.what()<<std::endl;return 2;}
}
