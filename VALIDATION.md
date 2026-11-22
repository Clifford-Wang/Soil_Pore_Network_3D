# Numerical verification | Pore-network model

An independent analytical and synthetic reference suite is included in the Windows build.

| Check | Result |
| --- | --- |
| Image partition, 59-voxel dumbbell | 59/59 pore voxels retained; X spanning only |
| Fully open 3³ Euclidean distance | Centre squared radius = 4 voxels² |
| Orthogonal throat section shape factors | Max. absolute error 4.16e-17, four rectangular sections, both extractors |
| Hagen–Poiseuille serial flow | Max. relative error 1.29e-16 |
| Capillary entry pressure and drainage | Thresholds 3.6, 4.8 and 14.4 kPa; expected saturation steps |
| Effective diffusion in serial tubes | Relative error 4.11e-16 |
| Pure-advection breakthrough | Relative-concentration RMSE 4.90e-4 |
| XLSX output | ZIP integrity and independent workbook parsing passed |

The full validation page presents geometric images, analytical curves, numerical parameters and interpretation:

**[Validation results and figures](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/tree/main/Validation)**

Synthetic numerical checks do not replace comparisons against independently segmented soil CT data or experimentally measured hydraulic functions. Physical NVIDIA GPU execution, performance and trial expiration also require hardware-specific checks.
