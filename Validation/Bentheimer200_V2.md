# Bentheimer200 — PNM v2 full-volume verification (2026-11-30)

## Data provenance and numerical setup

- Source: Muljadi (2015), Bentheimer Sandstone Dataset, Digital Porous Media Portal, DOI: https://doi.org/10.17612/P77P49
- Archived 200×200×200 binary crop: [aliraeini/pnm/tests/data/Bentheimer200.raw.gz](https://github.com/aliraeini/pnm/blob/main/tests/data/Bentheimer200.raw.gz).
- Source image SHA-256 (compressed): `1959001c927407a821ad2d4dc6c89dd09d3ab1da5641fbcf7a3e8a69ee1dec02`.
- Computed using the complete 200³ test image (no secondary cropping), voxel edge = 3.0035 μm; source label 0 = pore, 255 = solid.
- Two independently implemented PNM extractors; optional segmented-conduit hydraulic resistance enabled; primary drainage + experimental piston-only reverse imbibition enabled.
- Water/gas interfacial tension 0.03 N/m; drainage contact angle 30°; reverse piston threshold contact angle 0°; pressure range 0–150,000 Pa; pressure step 10,000 Pa; gas trapping connectivity mode enabled.
- Model is from the same patched v2 source as the Windows EXE, but the full 200³ benchmark was executed on the Linux host runner, not on a physical NVIDIA GPU.

## Independent geometric reference

The independently labeled raw voxel grid contains **1,550,250 pore voxels**, giving **19.378125%** porosity. Six-face (6-neighbour) connectivity yields **870 components**; voxel-scale spanning is present in X, Y, and Z.

## Model output

| Metric | Watershed | Maximal-sphere |
| --- | ---: | ---: |
| Conserved pore voxels | 1,550,250 | 1,550,250 |
| Porosity (%) | 19.378125 | 19.378125 |
| Pore bodies | 20,712 | 7,072 |
| Throats | 45,750 | 17,215 |
| Z-axis K_abs (m²) | 7.63243145798 × 10⁻¹² | 7.66440439335 × 10⁻¹² |
| Reverse piston-only steps | 16 | 16 |
| Reverse start S_w | 0.0154858893724 | 0.0154858893727 |
| Reverse finish S_w | 0.695925818416 | 0.849712626996 |

Full 200³ workflow: [GitHub Actions run 46369024697](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/actions/runs/46369024697).

## Validation interpretation

**Verified against raw CT data:** exact voxel pore-volume count and porosity for both network extractors; raw CT voxel connectivity reference calculated independently. **Program sanity checks:** finite positive Z-axis permeability with a spanning path; reverse piston-only saturation monotonicity and bounded relative phase conductances.

**Not independently verified:** pore/throat counts relative to Raeini pnextract (different extraction implementations), absolute permeability relative to same-volume experimental measurements, capillary pressure–saturation relative to experiments, reverse imbibition residual saturation, gas trapping topology under independently measured fluid states, and full model CUDA execution on a physical GPU.

The distinct final reverse water saturations of 0.696 and 0.850 are model predictions, not validation targets; this difference indicates material dependence on extraction methodology. No corner-film, snap-off or cooperative pore-body filling was modeled.

Do not interpret a successful execution or bounded state variable as quantitative validation of two-phase physics.
