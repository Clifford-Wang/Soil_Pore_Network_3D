# Numerical verification | Synthetic reference cases

The native PNM development suite tests these cases before each release:

| Check | Benchmark or invariant | Status |
| --- | --- | --- |
| Cubic Euclidean distance | Exact squared distance to outside for a completely open 3×3×3 volume at its centre is 4 voxels² | Pass (CPU reference) |
| Segmentation volume | Every pore voxel assigned to exactly one pore region; test dumbbell has 59 pore voxels | Pass (CPU reference) |
| Independent extraction | Watershed-marker and maximal-sphere-marker branches produce nonempty independently partitioned graphs | Pass (CPU reference) |
| Laminar flow | Serial circular tubes agree with Hagen–Poiseuille conductance and interior pressure | Pass (CPU reference) |
| Disconnected flow | Removing the central throat eliminates through-flow | Pass (CPU reference) |
| Quasi-static drainage | Water saturation is nonincreasing in increasing imposed capillary pressure | Pass (CPU reference) |
| Two-phase endpoint limits | Before air entry, \(k_{rw}=1\), \(k_{rg}=0\); completely invaded case approaches the reverse limits | Pass (CPU reference) |
| Solute transport | Deterministic concentration time series generated for a connected tube network | Pass (functional test) |
| XLSX workbook | Workbook ZIP integrity and independent `openpyxl` parsing of the multi-sheet output | Pass (format test) |
| GPU executable | Windows NVCC build and CUDA entry-pressure kernel | Pending private Actions build |
| Image benchmark | Quantitative comparison with independently analysed experimental or public micro-CT image data | Not yet performed |
| Hydrodynamic benchmark | Experimental drainage, permeability or breakthrough curves | Not yet performed |

Synthetic checks verify consistency of the discretization and solver for selected reference problems. They do not establish quantitative accuracy for arbitrary soil microstructures. Public benchmarks will be reported separately after a matched evaluation.
