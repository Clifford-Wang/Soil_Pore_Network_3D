# -*- coding: utf-8 -*-
"""Three-dimensional soil thawing; setter-style main as in taichi_LBM3D/Phase_change.

Only three solver files: MRT.py (D3Q19 MRT), Thermal.py (FVM enthalpy),
main_thaw.py (user parameters and batch output).  Each sample writes only
VTK XML rectilinear fields (.vtr) and one XLSX workbook, never CSV/NPZ/checkpoint or plot files.
"""
import os
import re
import time
import math
from pathlib import Path
from datetime import datetime, timedelta, timezone
import numpy as np
import taichi as ti
from openpyxl import Workbook
from Thermal import LB3D_Solver_Single_Phase_Solute

# ================================================================
# Paths, mesh and output frequencies -- edit here
# ================================================================
sample_dir = Path(r'G:\融化\本文所用代码\本文所用图像_200\未计算')
root_output_dir = Path(r'H:\融化\相变_自然对流_MRT_FVM')
NX, NY, NZ = 200, 200, 200
Total_time_step = 500000
vtk_output_frequency = 5000   # 0 = write only the last VTK
Calculation_results_output_frequency = 500
EXCLUDE_SAMPLES = ()           # e.g., (2, 5, 8); empty = all soil_sample_*.txt
# CUDA: switch ti.cuda to ti.cpu on the line below if necessary.
# No separate DEVICE or FLOW_CASE variable.


# ================================================================
# User parameters: same direct set_* calls as original Taichi3D.
# ================================================================
def configure_solver(lb3d_solute):
    lb3d_solute.set_force([0.0, 0.0, 0.0])
    lb3d_solute.set_viscosity(0.1)
    lb3d_solute.set_initial_temperature(-1.0)

    # z-bottom and z-top: non-slip for flow, fixed temperatures for heat.
    # x/y: periodic for both heat and flow.
    lb3d_solute.set_bc_periodic_x()
    lb3d_solute.set_bc_periodic_y()
    lb3d_solute.set_bc_wall_z0()
    lb3d_solute.set_bc_wall_z1()
    lb3d_solute.set_bc_periodic_temperature_x()
    lb3d_solute.set_bc_periodic_temperature_y()
    lb3d_solute.set_bc_constant_temperature_z_left(-1.0)
    lb3d_solute.set_bc_constant_temperature_z_right(3.0)

    lb3d_solute.set_solidus_temperature(-0.1)
    lb3d_solute.set_liquidus_temperature(0.1)
    lb3d_solute.set_liquid_thermal_diffusivity(0.02)
    lb3d_solute.set_solid_thermal_diffusivity(0.16)
    lb3d_solute.set_rock_thermal_diffusivity(0.24)
    lb3d_solute.set_specific_heat_liquid(4.0)
    lb3d_solute.set_specific_heat_solid(1.8)
    lb3d_solute.set_specific_heat_rock(2.0)
    lb3d_solute.set_latent_heat(320.0)
    lb3d_solute.set_ref_T(0.0)
    lb3d_solute.set_buoyancy_parameter(0.7)
    lb3d_solute.set_gravity(1.0e-5)  # =0: pure conduction (no MRT allocation)

    # Numerically conservative heat solver.  Do not clip temperature.
    lb3d_solute.set_thermal_precision('f64')
    lb3d_solute.set_thermal_method('euler')
    lb3d_solute.set_tvd(True)
    lb3d_solute.set_mrt_optimized(True)
    lb3d_solute.set_wall_buoyancy(False)
    lb3d_solute.set_thermal_params(fo_safety=0.5)
    lb3d_solute.set_face_projection(False)  # True: more expensive divergence-free faces


def beijing_clock():
    return datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S')


def elapsed_text(seconds):
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    return f'{h}h {m}m {s}s'


def natural_key(path):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)', path.name)]


def find_samples():
    if not sample_dir.is_dir():
        raise FileNotFoundError(f'Sample directory not found: {sample_dir}')
    samples = sorted((p for p in sample_dir.iterdir()
                      if re.fullmatch(r'soil_sample_\d+\.(?:txt|npy)', p.name, re.IGNORECASE)),
                     key=natural_key)
    exclude = {int(x) for x in EXCLUDE_SAMPLES}
    samples = [p for p in samples if int(re.search(r'_(\d+)$', p.stem).group(1)) not in exclude]
    if not samples:
        raise FileNotFoundError(f'No selected soil_sample_N.txt/.npy files found in {sample_dir}')
    if len({p.stem for p in samples}) != len(samples):
        raise RuntimeError('Duplicate sample names in batch')
    return samples


def create_excel(path, records, profile, parameters):
    """Atomic replacement of the *one* workbook per sample; temporary file removed."""
    if not records:
        raise RuntimeError('No diagnostic rows to write')
    wb = Workbook(write_only=True)
    sheet = wb.create_sheet('TimeSeries')
    columns = list(records[0])
    sheet.append(columns)
    for row in records:
        sheet.append([float(row[key]) if isinstance(row[key], np.generic) else row[key] for key in columns])
    sheet = wb.create_sheet('FinalZProfile')
    sheet.append(['z', 'T_avg_xy', 'T_avg_xy_pore_only', 'T_avg_xy_rock_only', 'liquid_fraction_pore_xy'])
    for row in profile:
        sheet.append(list(row))
    sheet = wb.create_sheet('Settings')
    sheet.append(['Parameter', 'Value'])
    for key, value in parameters.items():
        sheet.append([key, str(value) if isinstance(value, (tuple,list,Path)) else value])
    tmp = path.with_name(path.stem + '.writing.xlsx')
    try:
        wb.save(tmp)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def z_profile(T, F, pore):
    rows = []
    for z in range(T.shape[2]):
        p = pore[:, :, z]
        r = ~p
        rows.append((z, float(T[:, :, z].mean(dtype=np.float64)),
                     float(T[:, :, z][p].mean(dtype=np.float64)) if p.any() else None,
                     float(T[:, :, z][r].mean(dtype=np.float64)) if r.any() else None,
                     float(F[:, :, z][p].mean(dtype=np.float64)) if p.any() else None))
    return rows


def run_one(path, index, total):
    t_initial = time.perf_counter()
    folder = root_output_dir/path.stem
    # Prevent silently merging incompatible runs, while allowing an empty folder.
    if folder.exists() and any(folder.iterdir()):
        raise FileExistsError(f'Existing sample output, refusing to overwrite: {folder}')
    folder.mkdir(parents=True, exist_ok=True)
    ti.init(arch=ti.cuda, default_fp=ti.f32, offline_cache=True,
            device_memory_fraction=0.9, enable_fallback=False)
    # For CPU replace ti.cuda -> ti.cpu above, not inside the kernels.
    shape = (NX, NY, NZ)
    raw = np.load(path, allow_pickle=False) if path.suffix.lower() == '.npy' else np.loadtxt(path)
    rock = np.ascontiguousarray((raw if raw.shape == shape else raw.reshape(shape, order='F')) != 0, dtype=np.int32)
    n_fluid = int(np.count_nonzero(rock == 0))
    if n_fluid == 0:
        raise ValueError('Sample has no pore voxels')
    solver = LB3D_Solver_Single_Phase_Solute(NX, NY, NZ, n_fluid)
    solver.init_geo_from_numpy(rock)
    Tpath = sample_dir/'Temperature.txt'
    if Tpath.is_file():
        solver.init_concentration(str(Tpath))
    configure_solver(solver)
    solver.set_output_name(f'{path.stem}_simulation_output')
    solver.set_output_path(folder)
    solver.init_solute_simulation()
    pore = solver._rock == 0
    count = int(pore.sum())
    rock_count = int((~pore).sum())
    number = NX*NY*NZ
    k_s = solver.Cp_s*solver.niu_s
    k_l = solver.Cp_l*solver.niu_l
    k_rock = solver.Cp_solid*solver.niu_solid
    T_bottom, T_top = solver._thermal_bcs[4][1], solver._thermal_bcs[5][1]
    if solver._thermal_bcs[4][0] != 1 or solver._thermal_bcs[5][0] != 1:
        raise ValueError('Nu_top/Nu_bottom need fixed z-top and z-bottom temperatures')
    dT = T_top-T_bottom
    if dT<=0:raise ValueError('Top temperature must be warmer than bottom temperature')
    tm = 0.5*(solver.T_s+solver.T_l)
    ste = solver.Cp_l*(T_top-tm)/solver.Lt
    alpha_l = solver.niu_l
    pore_count = float(count)
    H0 = float(solver.rho_H.to_numpy().sum(dtype=np.float64))
    f0 = solver.rho_fl.to_numpy()
    ice0 = pore_count - float(f0[pore].sum(dtype=np.float64))
    init_lo = float(solver.rho_T.to_numpy().min())
    init_hi = float(solver.rho_T.to_numpy().max())
    del f0
    lo = min(T_bottom,T_top,init_lo)
    hi = max(T_bottom,T_top,init_hi)
    records=[]
    profile=None
    last_report=t_initial
    excel = folder / f'{path.stem}_diagnostics.xlsx'
    settings = dict(Sample=path.stem, Shape=(NX,NY,NZ), Porosity=count/number,
                    Viscosity=solver.niu, Gravity=solver.gravity, Buoyancy=solver.buoyancy_parameter,
                    Cp_ice=solver.Cp_s, Cp_water=solver.Cp_l, Cp_rock=solver.Cp_solid,
                    Alpha_ice=solver.niu_s, Alpha_water=solver.niu_l, Alpha_rock=solver.niu_solid,
                    K_ice=k_s, K_water=k_l, K_rock=k_rock,
                    Latent_heat=solver.Lt, Ts=solver.T_s, Tl=solver.T_l,
                    T_top=T_top, T_bottom=T_bottom, Ste=ste,
                    thermal_precision=solver._thermal_precision, thermal_method=solver._thermal_method,
                    face_projection=solver._face_projection, MRT_rates=tuple(solver.S_np),
                    MRT_optimized=solver.mrt_optimized, wall_buoyancy=solver.wall_buoyancy,
                    thermal_Fourier_safety=solver.fo_safety,
                    geometry=str(path), temperature_file=str(Tpath) if Tpath.is_file() else 'uniform',
                    flow_boundary=str(solver._flow_bcs), thermal_boundary=str(solver._thermal_bcs))
    if solver._has_flow:
        solver.stats()
        m0=float(solver.mass[None])
    else:m0=float(count)
    print('='*106)
    print(f'[Start] Sample: {path.stem} ({index}/{total})')
    print(f'  Geometry: {path}\n  Temperature: {Tpath if Tpath.is_file() else solver.initial_temperature}\n  Output: {folder}')
    print(f'[Geometry] {NX}×{NY}×{NZ} | pore={count:,} | mineral={rock_count:,} | phi={count/number:.6f}')
    print(f'[Model] D3Q19 MRT | nu={solver.niu:.6g} | Ste={ste:.6g} | '
          f'convection={solver._has_flow} | gravity={solver.gravity:.3e} | beta={solver.buoyancy_parameter:.3e}')
    print(f'[Thermal] Enthalpy FVM | {solver._thermal_method.upper()} | TVD={solver._tvd} | '
          f'precision={solver._thermal_precision} | projection={solver.projection} | BeijingTime={beijing_clock()}')
    try:
        for it in range(1,Total_time_step+1):
            solver.step()
            report=it%Calculation_results_output_frequency==0 or it==Total_time_step
            save=(vtk_output_frequency>0 and it%vtk_output_frequency==0) or it==Total_time_step
            if not (report or save):continue
            T=solver.rho_T.to_numpy();F=solver.rho_fl.to_numpy();H=solver.rho_H.to_numpy()
            if not all(np.isfinite(a).all() for a in (T,F,H)):
                raise FloatingPointError(f'Nonfinite T, liquid fraction or H: iter {it}')
            if float(T.min()) < lo - 1e-3 or float(T.max()) > hi + 1e-3:
                print(f'[PhysicalBoundWarning] {path.stem} iter={it}: '
                      f'T in [{T.min():g}, {T.max():g}], '
                      f'initial/boundary range [{lo:g}, {hi:g}]. '
                      'Values are recorded without clipping.', flush=True)
            if float(F.min()) < 0.0 or float(F.max()) > 1.0:
                print(f'[Warning] Liquid fraction outside [0,1] at iter={it}; not clipped')
            heat=solver
            ice=pore_count-float(F[pore].sum(dtype=np.float64))
            liquid=pore_count-ice
            Qt_bot,Qt_top,Qt_interface=map(float,heat.heat_totals())
            Hnow=float(H.sum(dtype=np.float64))
            Eerr=(Hnow-H0-Qt_bot-Qt_top)/max(abs(Qt_top)+abs(Qt_bot),1.)
            k_field=heat.k_field.to_numpy()
            topk=k_field[:,:,-1]
            bottomk=k_field[:,:,0]
            qtop=2*topk*(T_top-T[:,:,-1])
            qbot=2*bottomk*(T_bottom-T[:,:,0])
            Nutop=float(qtop.mean(dtype=np.float64))*NZ/(k_l*dT)
            Nubot=-float(qbot.mean(dtype=np.float64))*NZ/(k_l*dT)
            if solver._has_flow:
                solver.stats()
                Umax=float(solver.max_u[None]);drho=float(solver.max_drho[None])
                mass=float(solver.mass[None]);Merr=(mass-m0-float(solver.mass_boundary_cumulative[None]))/max(abs(m0),1.)
                heat.face_stats();div=float(heat.div_max[None])
            else:Umax=drho=Merr=div=0.;mass=m0
            if not all(math.isfinite(a) for a in (Eerr,Nutop,Nubot,Umax,drho,Merr,div)):
                raise FloatingPointError('Nonfinite diagnostics')
            row = dict(iter=it,Fo=alpha_l*it/(NZ*NZ),Ste=ste,
                       Nu_top=Nutop,Nu_bottom=Nubot,
                       avg_liquid_fraction_pore=liquid/pore_count,
                       ice_volume_fraction_bulk=ice/number,
                       liquid_volume_fraction_bulk=liquid/number,
                       porosity=count/number,
                       initial_ice_volume_fraction_bulk=ice0/number,
                       initial_latent_LU=solver.Lt*ice0,
                       remaining_latent_LU=solver.Lt*ice,
                       remaining_latent_fraction=ice/ice0 if ice0>0 else 0.,
                       latent_absorbed_LU=solver.Lt*(ice0-ice),
                       mean_T_all_C=float(T.mean(dtype=np.float64)),
                       mean_T_pore_C=float(T[pore].mean(dtype=np.float64)),
                       mean_T_rock_C=float(T[~pore].mean(dtype=np.float64)) if rock_count else None,
                       T_min_C=float(T.min()),T_max_C=float(T.max()),
                       total_H_LU=Hnow,initial_H_LU=H0,
                       enthalpy_change_LU=Hnow-H0,
                       sensible_H_LU=Hnow-solver.Lt*liquid,
                       q_cond_top_LU=float(qtop.sum(dtype=np.float64)),
                       q_cond_bottom_LU=float(-qbot.sum(dtype=np.float64)),
                       q_cond_top_rock_LU=float(qtop[~pore[:,:,-1]].sum(dtype=np.float64)),
                       q_cond_top_pore_LU=float(qtop[pore[:,:,-1]].sum(dtype=np.float64)),
                       cumulative_Q_top_LU=Qt_top,cumulative_Q_bottom_LU=Qt_bot,
                       cumulative_solid_to_pore_LU=Qt_interface,
                       cumulative_advective_top_LU=float(solver.Qadv_hi[None]),
                       cumulative_advective_bottom_LU=float(solver.Qadv_lo[None]),
                       mass_domain=mass,initial_mass_domain=m0,
                       mass_boundary_cumulative=float(solver.mass_boundary_cumulative[None]),
                       energy_residual_absolute=Hnow-H0-Qt_bot-Qt_top,
                       energy_residual=Eerr,mass_residual=Merr,
                       max_velocity=Umax,Mach=Umax*math.sqrt(3),density_deviation=drho,
                       face_divergence=div,thermal_substeps=solver.last_substeps,
                       elapsed_seconds=time.perf_counter()-t_initial)
            records.append(row)
            profile=z_profile(T,F,pore)
            now=time.perf_counter()
            print(f'[{path.stem}] iter={it}, elapsed={elapsed_text(now-t_initial)}, '
                  f'dt={now-last_report:.2f}s, BeijingTime={beijing_clock()}, '
                  f'max_v={Umax:.8e}, Fo={row["Fo"]:.6g}, Ste={ste:.6g}, '
                  f'Nu_top={Nutop:.6g}, Nu_bottom={Nubot:.6g}, '
                  f'fl={liquid/pore_count:.6g}, ice_bulk={ice/number:.6g}, '
                  f'Qlatent_left={solver.Lt*ice:.7g}, Tmean={row["mean_T_all_C"]:.4f}, '
                  f'Tmin={T.min():.4f}, Tmax={T.max():.4f}, '
                  f'Eerr={Eerr:.3e}, rho_dev={drho:.3e}, div={div:.3e}', flush=True)
            last_report=now
            if save:
                vtk=solver.export_VTK(it)
                create_excel(excel,records,profile,settings)
                print(f'[VTK] {Path(vtk).name} | [XLSX] {excel.name}',flush=True)
        create_excel(excel,records,profile,settings)
        print(f'[Finish] {path.stem} | {elapsed_text(time.perf_counter()-t_initial)}',flush=True)
    finally:
        if records and profile is not None:
            create_excel(excel,records,profile,settings)
        ti.reset()


def main():
    if NX<2 or NY<2 or NZ<2 or Total_time_step<1 or Calculation_results_output_frequency<1:
        raise ValueError('Invalid mesh, steps or report interval')
    if vtk_output_frequency<0:raise ValueError('VTK output frequency must be >=0')
    samples=find_samples()
    print('='*106)
    print(f'[Batch] {len(samples)} samples | Taichi CUDA | '
          f'{NX}×{NY}×{NZ} | steps={Total_time_step:,}',flush=True)
    print(f'[Output] VTK (.vtr) every {vtk_output_frequency or "final only"} | '
          f'one XLSX per sample | report every {Calculation_results_output_frequency}',flush=True)
    for index,path in enumerate(samples,1):
        run_one(path,index,len(samples))


if __name__=='__main__':
    main()