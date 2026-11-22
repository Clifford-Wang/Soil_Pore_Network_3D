# Soil Pore Network 3D | Native CUDA

A Windows x64 executable for extracting and analysing three-dimensional pore networks from segmented X-ray computed tomography volumes. Only executable releases and editable configuration files are distributed; numerical source files are not published.

## Model components

| Module | Computation |
| --- | --- |
| Image-based extraction | Distance-transform marker partition (`watershed`), maximal-inscribed-sphere marker partition (`maximal_sphere`), or both |
| Pore geometry | Volume, centroid, local/global inscribed radii and peaks, equivalent radius, exposed area, sphericity, 3D shape factor, isoperimetric quotient, principal axes, bounding volume, extent |
| Throat geometry | Contact area/perimeter, sampled orthogonal-section area/perimeter, cross-sectional shape factor \(G=A/P^2\), circularity \(4\pi G\), equivalent and inscribed radii, lengths, orientation |
| Network topology | Coordination, connected components, clusters and spanning, dead ends, branches, critical bottleneck diameter, bridges, articulation pores, cycle rank, 2-core, clustering, degree distribution |

The two extraction algorithms are independently written implementations of their general geometric principles. They are not asserted to reproduce the exact segmentation produced by a particular third-party library. The phrase *maximal-sphere* denotes the marker-selection and partition procedure implemented here, not full equivalence to a published generalized-network extraction implementation.

## Input and output

Place segmented binary volume files (`*.txt`) into `input/`. Each volume must contain `nx × ny × nz` integers (`0` for pore by default) in x-fastest order (`input_order=F`); adjust dimensions, voxel size and physical parameters in `config_pnm.txt`. Run `run_pnm.bat` on Windows with an NVIDIA CUDA-capable GPU.

Each input sample produces exactly one workbook, `output/<sample>.xlsx`. The geometry and topology outputs of interest are the independent `Pores_W/M`, `Throats_W/M`, `PoreGraph_W/M`, `Clusters_W/M`, `DegreeHist_W/M`, `Directions_W/M`, `Indicators_W/M`, `RadiusHist_W/M`, `Summary_W/M`, and `Checks_W/M` sheets and shared `Definitions`. The published binary is a **legacy build** and can still contain hydraulic and solute-transport sheets; this document does not endorse those outputs.

`W` identifies watershed-marker extraction; `M` identifies maximal-sphere-marker extraction. The supported verification scope is pore geometry, throat geometry and network connectivity. Physical settings remain configurable, but unsupported hydraulic predictions must not be presented as validated results.

## Physical interpretation

Metrics are identified by their basis in the workbook. Pore regions are discrete voxel partitions; six-face area counting has resolution-dependent stair-step error. The pore shape factor is \(V/S^{3/2}\), using the total region surface. Throat shape factor \(A/P^2\) is measured on a half-voxel raster of the image in a plane orthogonal to the adjacent pore centres at the partition contact centroid. `section_quality` identifies truncated or unresolved sections. The separate contact-patch shape factor is a geometric proxy and must not be interpreted as the planar throat section.

The network critical diameter is a graph-wide widest-path bottleneck, not a voxel-based morphological-opening diameter. This distinction should be retained when using tabulated results in publications.

## Numerical verification

`VALIDATION.md` documents analytical/synthetic unit checks and the independent TU Hamburg sand-CT checks of pore-volume conservation, connected components and X/Y/Z spanning. These results support the **geometry and topology** verification scope only. There is no accepted quantitative validation claim for absolute permeability of complex CT structures, or for CT-derived capillary-pressure curves, relative permeability or solute transport.

The previous TRT-LBM comparison did not meet a consistent cross-sample accuracy criterion and is excluded from the active benchmark set. Its tables and plot have been removed from the current branch; Git history retains the earlier record for traceability. The existing published EXE was built before this scope change and **has not been rebuilt to remove the unsupported solvers**.

## Runtime and licensing

Windows x64 + a compatible NVIDIA GPU. Each executable starts an independent **72-hour evaluation period on first execution**, with local Windows-protected trial state. No source code is distributed. Reproduction of a published result requires reporting binary segmentation, voxel resolution, extraction settings, boundary conditions and throat conductance assumptions.
