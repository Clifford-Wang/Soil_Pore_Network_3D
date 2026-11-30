# Bentheimer200 — PNM v2 versus Raeini pnflow (2026-11-30)

## Scope and provenance

Comparison uses the **same full 200×200×200** Bentheimer CT image (voxel size 3.0035 μm; 1,550,250 pore voxels; porosity 19.378125%) and water-wet `Bent200ww` reference results from [aliraeini/pnm](https://github.com/aliraeini/pnm/tree/main/tests/ref):

- [Reference `Bent200ww_summary.txt`](https://github.com/aliraeini/pnm/blob/main/tests/ref/Bent200ww_summary.txt) — 12-run averaged *pnflow regression baseline*, not an independent measured experimental curve.
- [Reference `Bent200ww_upscaled.tsv`](https://github.com/aliraeini/pnm/blob/main/tests/ref/Bent200ww_upscaled.tsv) — complete drainage and imbibition results.
- [Full-domain PNM CT consistency test](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/actions/runs/46369024697).
- [Matched-parameter full-pressure-range comparison](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/actions/runs/46369616636).
- [Additional conduit-length diagnostic](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/actions/runs/46370136813).

The v2 comparison used interfacial tension 0.03 N/m, two fluid viscosities 0.001 Pa·s, initial drainage angle 0°, reverse piston threshold 60° and pressure range -500000 to +500000 Pa at 2500 Pa steps (401 pressure states for each direction). The second diagnostic used the shorter interval -10000 to +50000 Pa and confirmed the same K and partial curve predictions.

**Remaining differences:** Raeini uses `CALC_BOX=0.1 0.9` (interior flow region), its own maximal-ball-derived 125-pore/191-throat reduced network, film/snap-off/trapping physics and the pnflow capillary event scheme. This code uses full-boundary PNM flow and simplified piston-only reversal. Thus differences below are **between two models**, not experimental uncertainty or absolute accuracy.

## Absolute permeability and geometry

| Indicator | Raeini PNFLOW water-wet reference | This PNM v2 Watershed | This PNM v2 Maximal sphere |
| --- | ---: | ---: | ---: |
| Network porosity | 0.1875 | 0.19378125 | 0.19378125 |
| Internal pore-body count | 125 | 20,712 | 7,072 |
| Throats | 191 | 45,750 | 17,215 |
| K_z (m²) | 1.69347 × 10⁻¹² | 7.63243145798 × 10⁻¹² | 7.66440439335 × 10⁻¹² |
| Relative deviation from PNFLOW K | — | +350.70% | +352.59% |

Watershed is only marginally closer to PNFLOW K. **Both models overestimate the comparison baseline by approximately 4.5×.** Because model boundary sampling and pore partition are different, this is **not** a validated relative error against lab-measured absolute permeability.

## Primary drainage Pc at equal Sw

Pa; PNM Pc values obtained through interpolation along modeled pressure–saturation curves:

| Water saturation | Raeini reference Pc | Watershed Pc | Maximal sphere Pc | Watershed relative discrepancy | Maximal sphere discrepancy |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.90 | 2635 | 2659.995 | 2647.307 | +0.95% | +0.47% |
| 0.70 | 2897.47 | 3385.838 | 3336.703 | +16.85% | +15.16% |
| 0.15 | 5494.44 | 6666.679 | 6120.036 | +21.33% | +11.39% |
| Mean absolute relative discrepancy of 3 points | — | — | — | 13.05% | **9.00%** |

**Of these two versions, maximal-sphere extraction better approaches the PNFLOW drainage benchmark.** Both predict a higher Pc as saturation falls.

## Reverse imbibition

| Metric | Raeini PNFLOW | Watershed piston-only | Maximal-sphere piston-only |
| --- | ---: | ---: | ---: |
| Initial irreducible water saturation after drainage | 0.011736 | 0.015486 | 0.015486 |
| Residual non-wetting fraction at end of reversal | 0.09236 | 0.312908 | 0.213186 |
| Imbibition Pc at Sw=0.40 (Pa) | 748.877 | 6124.911 | 3758.871 |
| Imbibition Pc at Sw=0.75 (Pa) | 489.598 | not reached | 2541.662 |

Even after sweeping Pc to -500 kPa, the piston-only models retain more gas than the PNFLOW baseline. Maximal sphere is **closer to the reference**, but the differences are still large. No direct validity against observed CT fluid occupation was established.

## CRITICAL: the segmented-conduit feature is inactive on this CT

Repeated benchmark runs with `segmented_conduit=false` and `segmented_conduit=true` produced **identical reported K and curve predictions** for both extractors. The direct XLSX throat geometry audit established:

| Throat geometry audit | Watershed | Maximal sphere |
| --- | ---: | ---: |
| Number of throats | 45,750 | 17,215 |
| Positive pore-side A lengths | **0** | **0** |
| Positive pore-side B lengths | **0** | **0** |
| Maximum pore-side A length (m) | **0** | **0** |
| Maximum pore-side B length (m) | **0** | **0** |

The source currently computes pore-side lengths from `max(0, centre_separation − assigned_throat_length)`; for this sample, the geometric assignment leaves no positive pore-side portions. Consequently the intended `pore–throat–pore` resistance is not active for Bentheimer200. A synthetic three-segment analytical test passed, but **that result does not establish proper CT-derived three-part geometry or improved CT K predictions**.

**Required correction:** independently define the pore-side and throat intervals from physical pore/throat interfaces with total conduit-length conservation, then rerun a matched comparison against reference single-phase flow. Do not add arbitrary lengths simply to fit the reference permeability.

## Verdict

- **Geometric pore voxel count and CT porosity:** both extractors match the segmented raw volume.
- **Drainage Pc versus PNFLOW numerical reference:** maximal sphere closer than Watershed, but not experimentally verified.
- **Reverse piston-only imbibition versus PNFLOW:** maximal sphere closer, **neither sufficiently agrees**.
- **Absolute permeability:** Watershed marginally closer to PNFLOW, both ~4.5× reference.
- **Three-segment conduit enhancement:** not activated on this real CT; must be fixed before claiming improvement.
- **Independent experimental ranking:** not yet possible from this reference alone.

These are **code-to-code benchmarking results, not experimental accuracy claims**. The existing Windows EXE was not recompiled as part of this report.
