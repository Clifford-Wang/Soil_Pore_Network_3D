# PNM v2 — pore-throat hydraulic geometry and piston-only imbibition

This is a **research-stage** extension of the existing Windows native CUDA PNM. It is not a complete implementation of Raeini pnflow. The original `SoilPoreNetworkCUDA.exe` remains unchanged.

## Important validation update (2026-11-30)

A full 200³ Bentheimer sandstone CT benchmark found that **all extracted pore-side conduit lengths equal zero** for both Watershed (45,750 throats) and maximal sphere (17,215 throats). Therefore `segmented_conduit=true` produces the same computed permeability as the original throat-only formulation in this CT volume. Although the synthetic three-resistance unit test passes, **the added CT-resolved three-part conduit feature is not working as intended on this real network**. Do not claim that it improves the absolute permeability.

The separate piston-only imbibition model also differs substantially from Raeini PNFLOW, because films, snap-off, cooperative filling and network treatment are not matched. See the [measured reference comparison](../Validation/Bentheimer200_vs_Raeini.md).

**Recommended for the current v2 EXE:** leave `segmented_conduit=false` for quantitative reporting until the geometric interface-length definition is fixed and revalidated. The old solver's real-CT permeability is itself not independently validated.

## Added features

1. `segmented_conduit=true` uses three ideal circular-cylinder resistances in series — pore segment A, throat segment, pore segment B — in the network pressure solver, with lengths estimated from the centre distance and the pore radii. `false` preserves the original throat-only calculation.
2. Adds `pore_segment_a_m`, `pore_segment_b_m`, `shape_factor_R2_over_4A`, `throat_to_min_pore_radius_ratio` to `Throats_W` and `Throats_M`. The existing `A/P^2` section factor is retained; the two factors are **not equivalent** in arbitrary throat sections.
3. `run_imbibition=true` performs a decreasing-capillary-pressure piston-only water injection sweep after initial primary drainage and outputs `Imbibition_PistonOnly_W` and `Imbibition_PistonOnly_M`. `enable_gas_trapping=true` holds disconnected gas regions in this simplified model. `imbibition_contact_angle_deg` is a configurable threshold.
4. Retains Watershed/maximal-sphere extraction, original drainage/Pc, absolute permeability, relative permeability, effective diffusion and solute modules.

## Scientific limitations

**Not implemented:** explicit contact-angle hysteresis with moving contact lines, non-circular corner/film geometries, snap-off, cooperative pore-body filling, full generalized pore network elements, quantitative real-CT validation of imbibition and effective phase conductivities.

Pore-side lengths are approximations, not segmented solid-to-interface lengths measured directly in CT. The present series resistance assumes Poiseuille flow in circular cross-sections. Simplified `Imbibition_PistonOnly` curves must not be interpreted as fully validated physical water-retention hysteresis.

## Release folder

The new binary will be named `SoilPoreNetworkCUDA_v2.exe` with `config_pnm_v2.txt` and `run_pnm_v2.bat`, alongside the original files in `Pore_Network/release/`, **only after the Windows CUDA reference test suite succeeds**. The 72-hour local trial guard is inherited from the original program.

No source code is distributed in the release folder or GitHub Release assets.
