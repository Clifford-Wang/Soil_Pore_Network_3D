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

Public-data tests have now also compared TU Hamburg sand CT segmentation against both network extractors (exact pore-volume conservation, connected components and X/Y/Z spanning), and five 150³ datasets against published independent TRT-LBM permeability benchmarks. [Public benchmark details and data](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/blob/main/Validation/Public_Datasets.md). Hydraulic predictions remain method- and sample-sensitive; these comparisons do not establish experimental accuracy for permeability or multiphase transport. The extra parallel-capillary test passed locally but is not yet part of the published encrypted runner payload. Physical NVIDIA GPU execution, performance and trial expiration require hardware-specific checks.
