# PNM v2 — private implementation and validation scope

This branch develops *optional* geometry and network-physics enhancements. Only Windows EXE and editable configuration files are intended for public distribution.

## Implemented and tested

- Optional three-part ideal-cylinder series resistance: end-pore A, throat, end-pore B. Uses the additive pressure-drop relation 1/g_total = 1/g_A + 1/g_throat + 1/g_B, preserving the original throat-only model by default.
- Estimated pore-side connection lengths (the leftover centre distance after the previous throat-length definition, divided proportionally to adjacent pore inscribed radii). These lengths are **geometric proxies** rather than directly measured physical interfaces.
- Independent section factors A/P² and r_inscribed²/(4 A) plus throat/minimum-neighbour-pore radius ratio.
- An optional **piston-only** reverse pressure sweep, initialized from a completed primary drainage at pc_max. Basic disconnected-gas trapping is available. Output is `Imbibition_PistonOnly_W` or `Imbibition_PistonOnly_M`, with saturation, effective phase conductance/relative permeability and gas occupation.
- Analytical tests for three resistances in series, Darcy flux continuity, the single-tube piston reverse cycle (monotonic water saturation and correct endpoints), plus the pre-existing extraction, flow, drainage, transport, diffusion, Excel regression tests.

## Not implemented yet — not to be claimed as supported

- Geometry-resolved corner half-angles, local film thickness, film conductivity and corner-to-corner connectivity.
- Snap-off and cooperative pore-body filling with validated entry thresholds.
- Contact-line dynamics, physical advancing/receding contact-angle hysteresis and correlated wettability fields.
- Full generalized pore network extraction (non-circular corner subelements).
- Quantitative validation for absolute permeability, capillary pressure curves and relative permeability in independent CT data.

## Configuration

`segmented_conduit=false` keeps original calculations; `true` switches pore/throat conductance to the three-part ideal-tube resistance.

`run_imbibition=false` keeps the old output; `true` adds a reverse pressure sweep. The reverse mode is a research approximation **without film, snap-off, or cooperative-filling physics**. The water inlet is the lower coordinate boundary and gas outlet the higher boundary, with quasi-static pressure decreasing from `pc_max_Pa` to `pc_min_Pa`. `enable_gas_trapping=true` holds disconnected gas clusters. `imbibition_contact_angle_deg` must be between 0 and 90 degrees in this version.

**Important:** The reverse-cycle curves must not be interpreted as experimentally validated soil imbibition results. The current model provides an engineering baseline for further implementation and comparison against established pnflow benchmark outputs.

## Repository/source handling

Public releases must contain only the EXE, configuration and launch script. The source is encrypted in the private repository, and the development patch is accessible only in this private branch. No source should be committed to public repositories or attached to releases.
