# Numerical verification | Pore-network model

An independent analytical and synthetic reference suite is included in the Windows build.

| Check | Result |
| --- | --- |
| Image partition, 59-voxel dumbbell | 59/59 pore voxels retained; X spanning only |
| Fully open 3³ Euclidean distance | Centre squared radius = 4 voxels² |
| Orthogonal throat section shape factors | Max. absolute error 4.16e-17, four rectangular sections, both extractors |
| Hagen–Poiseuille serial flow | Max. relative error 1.29e-16 |
| Capillary entry pressure and drainage | Thresholds 3.6, 4.8 and 14.4 kPa; expected saturation steps |
| Parallel capillaries: two-phase relative permeability | Exact `krw=1/17`, `krg=16/17` at intermediate drainage pressure; local host C++ test |
| Effective diffusion in serial tubes | Relative error 4.11e-16 |
| Pure-advection breakthrough | Relative-concentration RMSE 4.90e-4 |
| XLSX output | ZIP integrity and independent workbook parsing passed |

The full validation page presents geometric images, analytical curves, numerical parameters and interpretation:

**[Validation results and figures](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/tree/main/Validation)**

Public CT verification is restricted to the TU Hamburg sand segmentation: both extraction algorithms conserve pore-voxel volume and reproduce the six-neighbour connected-component count and X/Y/Z spanning status. [Geometry verification details](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/blob/main/Validation/Public_Datasets.md).

The listed flow, drainage, relative-permeability and solute cases are *idealized analytical/synthetic unit tests* only; they do not establish independent quantitative validity for complex CT-derived hydraulic or transport predictions. The earlier complex-CT permeability comparison did not satisfy the required quantitative criterion and has been removed from the current benchmark materials. The published executable predates this cleanup and is not a solver-stripped rebuild. A local parallel-capillary unit test is not part of the published encrypted runner payload; physical NVIDIA GPU operation and 72-hour trial expiry still require hardware-specific checks.
