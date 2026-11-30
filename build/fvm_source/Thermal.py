# -*- coding: utf-8 -*-
"""Solid-liquid phase change. Organization follows the supplied Thermal.py:
inherit the flow solver, recover material fields, advance heat, report, export.
The original RK4 temperature equation is replaced with conservative FV enthalpy.
No PR pressure work, gas-liquid EOS, temperature clipping or velocity bounds.
"""
import os
import math
import numpy as np
import taichi as ti
from pyevtk.hl import gridToVTK
from MRT import LB3D_Solver_Single_Phase


@ti.data_oriented
class LB3D_Solver_Single_Phase_Solute(LB3D_Solver_Single_Phase):
    def __init__(self, nx, ny, nz, n_fluid, thermal_dtype=ti.f64):
        super().__init__(nx, ny, nz, n_fluid)
        self.Cp_l = 4.0
        self.Cp_s = 1.8
        self.Cp_solid = 2.0
        self.niu_l = 0.02
        self.niu_s = 0.16
        self.niu_solid = 0.24
        self.Lt = 320.0
        self.T_s = -0.1
        self.T_l = 0.1
        self.initial_temperature = -1.0
        self._temperature_input = None
        self._thermal_bcs = [(0, 0.0) for _ in range(6)]
        self._thermal_method = 'euler'
        self._thermal_precision = 'f64' if thermal_dtype == ti.f64 else 'f32'
        self._tvd = True
        self._face_projection = False
        self._thermal_optimized = True
        self.harmonic_phase_conductivity = True
        self.dx = 1.0
        self.fo_safety = 0.5
        self.thermal_substeps = 1
        self.last_substeps = 1
        self.step_id = 0
        self.div_tol = 1.e-7

    def set_specific_heat_liquid(self, v):
        self.Cp_l = float(v)

    def set_specific_heat_solid(self, v):
        self.Cp_s = float(v)

    def set_specific_heat_rock(self, v):
        self.Cp_solid = float(v)

    def set_liquid_thermal_diffusivity(self, v):
        self.niu_l = float(v)

    def set_solid_thermal_diffusivity(self, v):
        self.niu_s = float(v)

    def set_rock_thermal_diffusivity(self, v):
        self.niu_solid = float(v)

    def set_latent_heat(self, v):
        self.Lt = float(v)

    def set_solidus_temperature(self, v):
        self.T_s = float(v)

    def set_liquidus_temperature(self, v):
        self.T_l = float(v)

    def set_initial_temperature(self, v):
        self.initial_temperature = float(v)

    def set_face_projection(self, v):
        self._face_projection = bool(v)

    def set_thermal_optimized(self, enabled=True):
        """Equivalent arithmetic paths; False is for regression/performance comparison."""
        self._thermal_optimized = bool(enabled)

    def set_thermal_method(self, v):
        if v not in ('euler', 'rk3'):
            raise ValueError('thermal method must be euler or rk3')
        self._thermal_method = v

    def set_thermal_precision(self, v):
        if v not in ('f32', 'f64'):
            raise ValueError('precision must be f32 or f64')
        self._thermal_precision = v

    def set_tvd(self, v):
        self._tvd = bool(v)

    def _set_thermal_face(self, axis, side, kind, T=0.0):
        self._thermal_bcs[axis * 2 + side] = (kind, float(T))

    def set_bc_constant_temperature_x_left(self, T):
        self._set_thermal_face(0, 0, 1, T)

    def set_bc_constant_temperature_x_right(self, T):
        self._set_thermal_face(0, 1, 1, T)

    def set_bc_constant_temperature_y_left(self, T):
        self._set_thermal_face(1, 0, 1, T)

    def set_bc_constant_temperature_y_right(self, T):
        self._set_thermal_face(1, 1, 1, T)

    def set_bc_constant_temperature_z_left(self, T):
        self._set_thermal_face(2, 0, 1, T)

    def set_bc_constant_temperature_z_right(self, T):
        self._set_thermal_face(2, 1, 1, T)

    def set_bc_adiabatic_x_left(self, v=True):
        if v:
            self._set_thermal_face(0, 0, 2)

    def set_bc_adiabatic_x_right(self, v=True):
        if v:
            self._set_thermal_face(0, 1, 2)

    def set_bc_adiabatic_y_left(self, v=True):
        if v:
            self._set_thermal_face(1, 0, 2)

    def set_bc_adiabatic_y_right(self, v=True):
        if v:
            self._set_thermal_face(1, 1, 2)

    def set_bc_adiabatic_z_left(self, v=True):
        if v:
            self._set_thermal_face(2, 0, 2)

    def set_bc_adiabatic_z_right(self, v=True):
        if v:
            self._set_thermal_face(2, 1, 2)

    def set_bc_periodic_temperature_x(self):
        self._set_thermal_face(0, 0, 0)
        self._set_thermal_face(0, 1, 0)

    def set_bc_periodic_temperature_y(self):
        self._set_thermal_face(1, 0, 0)
        self._set_thermal_face(1, 1, 0)

    def set_bc_periodic_temperature_z(self):
        self._set_thermal_face(2, 0, 0)
        self._set_thermal_face(2, 1, 0)

    def init_concentration(self, filename):
        """Read original Temperature.txt in Fortran order (same as Taichi3D)."""
        data = np.load(filename, allow_pickle=False) if str(filename).lower().endswith('.npy') else np.loadtxt(filename, dtype=np.float64)
        shape = (self.nx, self.ny, self.nz)
        if data.size != int(np.prod(shape)):
            raise ValueError('temperature file dimensions do not match geometry')
        data = data if data.shape == shape else data.reshape(shape, order='F')
        if not np.isfinite(data).all():
            raise ValueError('nonfinite input temperature')
        self._temperature_input = np.ascontiguousarray(data, dtype=np.float64)

    def set_thermal_params(self, fo_safety=0.5):
        # Explicit stability coefficient, not a cap on any physical variable.
        if not 0.0 < fo_safety <= 0.5:
            raise ValueError('Choose a positive stability coefficient <= 0.5')
        self.fo_safety = float(fo_safety)

    def set_thermal_grid_spacing(self, dx):
        if dx <= 0.0:
            raise ValueError('Grid spacing must be positive')
        self.dx = float(dx)
        self.x = np.arange(self.nx+1, dtype=np.float64)*self.dx
        self.y = np.arange(self.ny+1, dtype=np.float64)*self.dx
        self.z = np.arange(self.nz+1, dtype=np.float64)*self.dx

    def set_phase_conductivity_harmonic(self, enabled):
        self.harmonic_phase_conductivity = bool(enabled)

    def init_solute_simulation(self):
        if self._rock is None:
            raise RuntimeError('Call init_geo first')
        if min(self.niu, self.Cp_s, self.Cp_l, self.Cp_solid, self.niu_s, self.niu_l, self.niu_solid, self.Lt) <= 0:
            raise ValueError('Physical properties must be positive')
        self.cs, self.cl, self.cr = self.Cp_s, self.Cp_l, self.Cp_solid
        self.ks, self.kl, self.kr = self.cs*self.niu_s, self.cl*self.niu_l, self.cr*self.niu_solid
        self.L, self.Ts, self.Tl = self.Lt, self.T_s, self.T_l
        self.hs = self.cs*self.Ts
        self.hl = self.cl*self.Tl+self.L
        if self.Ts > self.Tl or self.hl <= self.hs:
            raise ValueError('Invalid phase-change enthalpy interval')
        self.harm = self.harmonic_phase_conductivity
        self.fp = ti.f64 if self._thermal_precision == 'f64' else ti.f32
        self.tvd = self._tvd
        self.bc_mode = tuple(int(b[0]) for b in self._thermal_bcs)
        self.bc_temperature = tuple(float(b[1]) for b in self._thermal_bcs)
        for d in range(3):
            if (self.bc_mode[2*d] == 0) != (self.bc_mode[2*d+1] == 0):
                raise ValueError('Periodic thermal faces must be paired')
        self.periodic = tuple(self.bc_mode[2*d] == 0 for d in range(3))
        enable_flow = any(v != 0.0 for v in (self.fx, self.fy, self.fz, self.gravity*self.buoyancy_parameter)) or any(b[0] in (1,2) for b in self._flow_bcs)
        super().init_simulation(enable_flow=enable_flow)
        self.projection = self._face_projection and self._has_flow
        if self.projection and self.has_open_bc:
            raise ValueError('Optional closed-domain face projection is not defined for open flow boundaries')
        if self._has_flow and self.periodic != self.flow_periodic:
            raise ValueError('Coupled heat and flow periodic directions must match')
        self.rho_H = ti.field(self.fp, shape=self.shape)
        self.rho_T = ti.field(self.fp, shape=self.shape)
        self.rho_fl = ti.field(self.fp, shape=self.shape)
        self.k_field = ti.field(self.fp, shape=self.shape)
        self.rhocv_field = ti.field(self.fp, shape=self.shape)
        self.H_stage = ti.field(self.fp, shape=self.shape) if self._thermal_method == 'rk3' else None
        self.Qlo = ti.field(ti.f64, shape=())
        self.Qhi = ti.field(ti.f64, shape=())
        self.Qint = ti.field(ti.f64, shape=())
        self.Qadv_lo = ti.field(ti.f64, shape=())
        self.Qadv_hi = ti.field(ti.f64, shape=())
        self.face_max = ti.field(ti.f32, shape=())
        self.div_max = ti.field(ti.f32, shape=())
        if self._has_flow:
            self.active = ti.field(ti.i32, shape=self.shape)
            self.face = ti.Vector.field(3, ti.f32, shape=self.n_fluid)
        if self.projection:
            self.phi = ti.field(ti.f32, shape=self.n_fluid)
            self.r = ti.field(ti.f32, shape=self.n_fluid)
            self.p = ti.field(ti.f32, shape=self.n_fluid)
            self.Ap = ti.field(ti.f32, shape=self.n_fluid)
            self.rr = ti.field(ti.f64, shape=())
            self.pAp = ti.field(ti.f64, shape=())
        # Preclassify only the *fixed* geometry. No temperature, phase or velocity cutoff.
        if self._thermal_optimized:
            self._init_thermal_geometry()
        self.report_sum = ti.field(ti.f64, shape=8)
        self.report_minT = ti.field(ti.f64, shape=())
        self.report_maxT = ti.field(ti.f64, shape=())
        self.report_minF = ti.field(ti.f64, shape=())
        self.report_maxF = ti.field(ti.f64, shape=())
        self.report_invalid = ti.field(ti.i32, shape=())
        self.report_z = ti.field(ti.f64, shape=(self.nz, 4))
        self._report_z_pore = np.count_nonzero(self._rock == 0, axis=(0, 1))
        self.projection_steps = 0
        self.projection_skipped = 0
        # Conservative bound uses maximum material/interface conductivity divided
        # by the smallest local dH/dT, including half-cell Dirichlet distances.
        kmax = max(self.ks, self.kl, self.kr)
        cpmin = min(self.cs, self.cl)
        if self.Tl > self.Ts:
            cpmin = min(cpmin, (self.hl-self.hs)/(self.Tl-self.Ts))
        rate = max(2.0*max(self.ks,self.kl)*kmax/(max(self.ks,self.kl)+kmax)/cpmin,
                   2.0*self.kr*kmax/(self.kr+kmax)/self.cr,
                   max(self.ks,self.kl)/cpmin, self.kr/self.cr)
        faces = 0
        for d in range(3):
            if self.shape[d] > 1:
                faces += 2
                if self.bc_mode[2*d] == 1 or self.bc_mode[2*d+1] == 1:
                    faces += 1  # at most one external face per cell in this direction
            else:
                faces += 2*sum(self.bc_mode[2*d+s] == 1 for s in range(2))
        self.cond_rate = faces*rate/self.dx**2
        self.adv_factor = 6.0*max(self.cs,self.cl)/cpmin/self.dx
        self.initialize_enthalpy()
        self.recover_thermal_material_fields(self.rho_H, True)
        if self._has_flow:
            self.compute_macro_from_f(self.rho_T, self.rho_fl)
        self.initial_H = float(self.rho_H.to_numpy().sum(dtype=np.float64))
        self.initial_mass = self.get_total_mass()
        self.initial_liquid_volume = float(self.rho_fl.to_numpy()[self._rock == 0].sum(dtype=np.float64))

    def _init_thermal_geometry(self):
        """Tag interior mineral cells and allocate local energy ledgers only at
        physical boundaries and mineral/pore contacts. One writer per ledger.
        -2: homogeneous mineral stencil, -1: other non-diagnostic cells.
        Nonnegative: compact diagnostic index. Uses actual thermal periodicity.
        """
        rock = self._rock != 0
        boundary = np.zeros(self.shape, dtype=bool)
        contact = np.zeros(self.shape, dtype=bool)
        for d in range(3):
            for sign in (-1, 1):
                other = np.roll(rock, -sign, axis=d)
                if not self.periodic[d]:
                    edge = [slice(None)] * 3
                    edge[d] = 0 if sign == -1 else -1
                    edge = tuple(edge)
                    boundary[edge] = True
                    other[edge] = rock[edge]
                contact |= rock & ~other
        diagnostic = boundary | contact
        mapping = np.full(self.shape, -1, dtype=np.int32)
        mapping[rock & ~diagnostic] = -2
        count = int(np.count_nonzero(diagnostic))
        mapping[diagnostic] = np.arange(count, dtype=np.int32)
        self.thermal_site_kind = ti.field(ti.i32, shape=self.shape)
        self.thermal_site_kind.from_numpy(mapping)
        self.thermal_ledger = ti.Vector.field(5, ti.f64, shape=max(1, count))
        self.thermal_ledger.fill(0.0)
        self.thermal_diagnostic_nodes = count
        self.thermal_interior_rock_nodes = int(np.count_nonzero(mapping == -2))
        print(f'[Thermal] Interior mineral={self.thermal_interior_rock_nodes:,}; local heat ledgers={count:,}')

    def initialize_enthalpy(self):
        if self._temperature_input is None:
            self.rho_T.fill(self.initial_temperature)
        else:
            self.rho_T.from_numpy(np.ascontiguousarray(self._temperature_input, dtype=np.float64 if self._thermal_precision == 'f64' else np.float32))
        self._initialize_enthalpy_kernel()
        for field in (self.Qlo, self.Qhi, self.Qint, self.Qadv_lo, self.Qadv_hi):
            field[None] = 0.0
        if self._thermal_optimized:
            self.thermal_ledger.fill(0.0)

    def init_temperature(self, T_init=None):
        self.set_initial_temperature(self.initial_temperature if T_init is None else T_init)

    @ti.func
    def initial_h(self, I, T0):
        h = ti.cast(0.0, self.fp)
        T0 = ti.cast(T0, self.fp)
        if self.solid[I] > 0:
            h = self.cr * T0
        elif T0 < self.Ts:
            h = self.cs * T0
        elif T0 > self.Tl:
            h = self.cl * T0 + self.L
        elif ti.static(self.Tl == self.Ts):
            h = self.hs
        else:
            h = self.hs + (self.hl - self.hs) * (T0 - self.Ts) / (self.Tl - self.Ts)
        return h

    @ti.kernel
    def _initialize_enthalpy_kernel(self):
        for I in ti.grouped(self.solid):
            self.rho_H[I] = self.initial_h(I, self.rho_T[I])

    @ti.kernel
    def recover_thermal_material_fields(self, H: ti.template(), initialize: ti.template()):
        for I in ti.grouped(self.solid):
            h = H[I]
            t = ti.cast(0.0, self.fp)
            f = ti.cast(0.0, self.fp)
            k = ti.cast(self.kr, self.fp)
            c = ti.cast(self.cr, self.fp)
            if self.solid[I] > 0:
                t = h / self.cr
            else:
                if h < self.hs:
                    t = h / self.cs
                    f = 0.0
                elif h > self.hl:
                    t = (h - self.L) / self.cl
                    f = 1.0
                else:
                    f = (h - self.hs) / (self.hl - self.hs)
                    t = self.Ts + (self.Tl - self.Ts) * f
                c = (1.0 - f) * self.cs + f * self.cl
                if ti.static(self.harm > 0.5):
                    k = 1.0 / ((1.0 - f) / self.ks + f / self.kl)
                else:
                    k = (1.0 - f) * self.ks + f * self.kl
            self.rho_T[I] = t
            if ti.static(initialize or not self._thermal_optimized):
                self.rho_fl[I] = f
                self.rhocv_field[I] = c
                self.k_field[I] = k
            else:
                # Fixed mineral conductivity and heat capacity never change.
                if self.solid[I] == 0:
                    self.rho_fl[I] = f
                    self.rhocv_field[I] = c
                    self.k_field[I] = k

    @ti.func
    def neighbor(self, I, d: ti.template(), sign: ti.template()):
        J = I
        J[d] += sign
        valid = 1
        if ti.static(self.periodic[d]):
            if J[d] < 0:
                J[d] += ti.static(self.shape[d])
            elif J[d] >= ti.static(self.shape[d]):
                J[d] -= ti.static(self.shape[d])
        elif J[d] < 0 or J[d] >= ti.static(self.shape[d]):
            valid = 0
        return (J, valid)

    @ti.kernel
    def build_faces(self):
        self.face_max[None] = 0.0
        for idx in range(self.n_fluid):
            I = self.fluid_xyz[idx]
            value = ti.Vector.zero(ti.f32, 3)
            a = 0
            local_max = ti.cast(0.0, ti.f32)
            if self.rho_fl[I] > 0.0:
                a = 1
                for d in ti.static(range(3)):
                    J, valid = self.neighbor(I, d, 1)
                    if valid == 1:
                        nb = self.grid_to_idx[J]
                        if nb >= 0:
                            if self.rho_fl[J] > 0.0:
                                value[d] = 0.5*(self.v[idx][d]+self.v[nb][d])
                    else:
                        if ti.static(self.bc_kind[2*d+1] == 1 or self.bc_kind[2*d+1] == 2):
                            value[d] = self.v[idx][d]
                    if ti.static(self.bc_kind[2*d] == 1 or self.bc_kind[2*d] == 2):
                        if I[d] == 0:
                            local_max = ti.max(local_max, ti.abs(self.v[idx][d]))
            self.active[I] = a
            self.face[idx] = value
            for d in ti.static(range(3)):
                local_max = ti.max(local_max, ti.abs(value[d]))
            if local_max != 0.0:
                ti.atomic_max(self.face_max[None], local_max)

    @ti.func
    def face_normal_velocity(self, I, J, d: ti.template(), sign: ti.template()):
        vn = ti.cast(0.0, ti.f32)
        if ti.static(sign == 1):
            vn = self.face[self.grid_to_idx[I]][d]
        else:
            vn = -self.face[self.grid_to_idx[J]][d]
        return vn

    @ti.func
    def divergence(self, I):
        idx = self.grid_to_idx[I]
        div = ti.cast(0.0, ti.f32)
        for d in ti.static(range(3)):
            div += self.face[idx][d]
            J, valid = self.neighbor(I, d, -1)
            if valid == 1:
                nb = self.grid_to_idx[J]
                if nb >= 0:
                    div -= self.face[nb][d]
            elif ti.static(self.bc_kind[2*d] == 1 or self.bc_kind[2*d] == 2):
                if self.active[I] == 1:
                    div -= self.v[idx][d]
        return div

    @ti.func
    def lap(self, x: ti.template(), n):
        I = self.fluid_xyz[n]
        val = 0.0
        if self.active[I] == 1:
            for d in ti.static(range(3)):
                for sign in ti.static((-1, 1)):
                    J, valid = self.neighbor(I, d, sign)
                    if valid == 1:
                        if self.active[J] == 1:
                            val += x[n] - x[self.grid_to_idx[J]]
        return val

    @ti.kernel
    def pcg_start(self):
        self.rr[None] = 0.0
        self.div_max[None] = 0.0
        for n in self.phi:
            if self.active[self.fluid_xyz[n]] == 0:
                self.phi[n] = 0.0
        for n in self.phi:
            I = self.fluid_xyz[n]
            r = 0.0
            if self.active[I] == 1:
                r = self.divergence(I) - self.lap(self.phi, n)
            self.r[n] = r
            self.p[n] = r
            self.rr[None] += ti.cast(r, ti.f64) ** 2
            ti.atomic_max(self.div_max[None], ti.abs(r))

    @ti.kernel
    def pcg_matvec(self):
        self.pAp[None] = 0.0
        for n in self.p:
            z = self.lap(self.p, n)
            self.Ap[n] = z
            self.pAp[None] += ti.cast(z, ti.f64) * ti.cast(self.p[n], ti.f64)

    @ti.kernel
    def pcg_update(self, a: ti.f32):
        self.rr[None] = 0.0
        self.div_max[None] = 0.0
        for n in self.p:
            self.phi[n] += a * self.p[n]
            r = self.r[n] - a * self.Ap[n]
            self.r[n] = r
            self.rr[None] += ti.cast(r, ti.f64) ** 2
            ti.atomic_max(self.div_max[None], ti.abs(r))

    @ti.kernel
    def pcg_direction(self, b: ti.f32):
        for n in self.p:
            self.p[n] = self.r[n] + b * self.p[n]

    @ti.kernel
    def correct_faces(self):
        for n in self.phi:
            I = self.fluid_xyz[n]
            if self.active[I] == 1:
                for d in ti.static(range(3)):
                    J, valid = self.neighbor(I, d, 1)
                    if valid == 1:
                        if self.active[J] == 1:
                            self.face[n][d] -= self.phi[n] - self.phi[self.grid_to_idx[J]]

    @ti.kernel
    def face_stats(self):
        self.face_max[None] = 0.0
        self.div_max[None] = 0.0
        if ti.static(self._has_flow):
            for n in self.fluid_xyz:
                I = self.fluid_xyz[n]
                for d in ti.static(range(3)):
                    ti.atomic_max(self.face_max[None], ti.abs(self.face[n][d]))
                ti.atomic_max(self.div_max[None], ti.abs(self.divergence(I)))

    def project_faces(self):
        self.pcg_start()
        rr = float(self.rr[None])
        k = 0
        while float(self.div_max[None]) > self.div_tol * 0.25:
            self.pcg_matvec()
            den = float(self.pAp[None])
            if not np.isfinite(den) or den <= 0.0 or k >= 2000:
                raise RuntimeError('face projection CG failed')
            self.pcg_update(rr / den)
            rnew = float(self.rr[None])
            self.pcg_direction(rnew / max(rr, 1e-300))
            rr = rnew
            k += 1
        self.correct_faces()
        self.face_stats()
        if float(self.div_max[None]) > self.div_tol:
            raise RuntimeError('true face divergence exceeds tolerance')
        self.projection_steps += k
        self.projection_skipped += int(k == 0)

    @ti.func
    def _minmod(self, a: ti.f64, b: ti.f64) -> ti.f64:
        out = ti.cast(0.0, ti.f64)
        if a * b > 0.0:
            out = ti.min(ti.abs(a), ti.abs(b)) * ti.math.sign(a)
        return out

    @ti.func
    def _harmonic_mean(self, a, b):
        return 2.0*a*b/(a+b)

    @ti.kernel
    def _fvm_enthalpy_stage(self, source: ti.template(), dest: ti.template(), dt: ti.f64, base_weight: ti.f64, stage_weight: ti.f64, energy_weight: ti.f64):
        # All neighboring values come from the recovered material arrays; source
        # and destination may alias without reading a partially updated neighbor.
        for I in ti.grouped(self.solid):
            T0 = self.rho_T[I]
            k0 = self.k_field[I]
            net = ti.cast(0.0, ti.f64)
            qlo = ti.cast(0.0, ti.f64)
            qhi = ti.cast(0.0, ti.f64)
            qint = ti.cast(0.0, ti.f64)
            qadv_lo = ti.cast(0.0, ti.f64)
            qadv_hi = ti.cast(0.0, ti.f64)
            site_kind = -1
            if ti.static(self._thermal_optimized):
                site_kind = self.thermal_site_kind[I]
            if site_kind == -2:
                # Homogeneous mineral: no phase change, advection, interface
                # diagnostic or external face. Same six face fluxes as before.
                k_face = self._harmonic_mean(k0, k0)
                for d in ti.static(range(3)):
                    for sign in ti.static((-1, 1)):
                        J, valid = self.neighbor(I, d, sign)
                        net += k_face * (self.rho_T[J] - T0) / self.dx
            else:
                for d in ti.static(range(3)):
                    for sign in ti.static((-1, 1)):
                        J, valid = self.neighbor(I, d, sign)
                        q = ti.cast(0.0, ti.f64)
                        if valid == 1:
                            q = self._harmonic_mean(k0, self.k_field[J])*(self.rho_T[J]-T0)/self.dx
                            if self.solid[I] == 1 and self.solid[J] == 0:
                                qint -= q
                            if ti.static(self._has_flow):
                                if self.active[I] == 1 and self.active[J] == 1:
                                    vn = self.face_normal_velocity(I, J, d, sign)
                                    up, down = I, J
                                    if vn < 0.0:
                                        up, down = J, I
                                    enthalpy = self.rhocv_field[up]*self.rho_T[up]
                                    if ti.static(self.tvd):
                                        if self.rho_fl[up] >= 1.0 and self.rho_fl[down] >= 1.0:
                                            back = up
                                            available = 0
                                            if vn >= 0.0:
                                                back, available = self.neighbor(up, d, -sign)
                                            else:
                                                back, available = self.neighbor(up, d, sign)
                                            if available == 1:
                                                if self.active[back] == 1 and self.rho_fl[back] >= 1.0:
                                                    enthalpy += 0.5*self.rhocv_field[up]*self._minmod(self.rho_T[up]-self.rho_T[back], self.rho_T[down]-self.rho_T[up])
                                    q -= vn*enthalpy
                        else:
                            b = ti.static(2*d+(sign+1)//2)
                            if ti.static(self.bc_mode[b] == 1):
                                q = 2.0*k0*(ti.cast(self.bc_temperature[b], ti.f64)-T0)/self.dx
                            # Adiabatic face has zero conductive flux. If an explicitly
                            # open flow face is selected, add its sensible heat flux.
                            if ti.static(self._has_flow and (self.bc_kind[b] == 1 or self.bc_kind[b] == 2)):
                                if self.active[I] == 1:
                                    vn = sign*self.v[self.grid_to_idx[I]][d]
                                    sensible = self.rhocv_field[I]*T0
                                    if vn < 0.0:
                                        if ti.static(self.bc_mode[b] == 1):
                                            sensible = self.cl*ti.cast(self.bc_temperature[b], ti.f64)
                                    qa = -vn*sensible
                                    q += qa
                                    if ti.static(sign == -1):
                                        qadv_lo += qa
                                    else:
                                        qadv_hi += qa
                            if ti.static(sign == -1):
                                qlo += q
                            else:
                                qhi += q
                        net += q
            Hnext = base_weight*self.rho_H[I]+stage_weight*(source[I]+dt*net/self.dx)
            dest[I] = ti.cast(Hnext, self.fp)
            factor = dt*energy_weight/self.dx
            if ti.static(self._thermal_optimized):
                if site_kind >= 0:
                    # One cell owns this entry; direct stores, not global atomics.
                    if qlo != 0.0 or qhi != 0.0 or qint != 0.0 or qadv_lo != 0.0 or qadv_hi != 0.0:
                        q_old = self.thermal_ledger[site_kind]
                        self.thermal_ledger[site_kind] = q_old + factor * ti.Vector([qlo, qhi, qint, qadv_lo, qadv_hi])
            else:
                self.Qlo[None] += factor*qlo
                self.Qhi[None] += factor*qhi
                self.Qint[None] += factor*qint
                self.Qadv_lo[None] += factor*qadv_lo
                self.Qadv_hi[None] += factor*qadv_hi

    def estimate_stable_substeps(self, dt=1.0):
        vmax = float(self.face_max[None]) if self._has_flow else 0.0
        if not math.isfinite(vmax):
            raise FloatingPointError('Nonfinite computed face velocity')
        return max(1, math.ceil(dt*(self.cond_rate+self.adv_factor*vmax)/self.fo_safety))

    def configure_thermal_substeps(self, dt=1.0, verbose=False):
        self.thermal_substeps = self.estimate_stable_substeps(dt)
        if verbose:
            print(f'[Thermal] Auto substeps = {self.thermal_substeps}')
        return self.thermal_substeps

    def _fvm_substep(self, dt):
        if self._thermal_method == 'euler':
            self._fvm_enthalpy_stage(self.rho_H, self.rho_H, dt, 0.0, 1.0, 1.0)
        else:
            self._fvm_enthalpy_stage(self.rho_H, self.H_stage, dt, 0.0, 1.0, 1.0/6.0)
            self.recover_thermal_material_fields(self.H_stage, False)
            self._fvm_enthalpy_stage(self.H_stage, self.H_stage, dt, 0.75, 0.25, 1.0/6.0)
            self.recover_thermal_material_fields(self.H_stage, False)
            self._fvm_enthalpy_stage(self.H_stage, self.rho_H, dt, 1.0/3.0, 2.0/3.0, 2.0/3.0)
        self.recover_thermal_material_fields(self.rho_H, False)

    def step(self, dt=1.0):
        if not self._initialized:
            raise RuntimeError('Call init_solute_simulation first')
        if self._has_flow:
            if dt != 1.0:
                raise ValueError('D3Q19 flow advances with lattice dt=1')
            self.flow_step(self.rho_T, self.rho_fl)
            self.build_faces()
            if self.projection:
                self.project_faces()
        self.last_substeps = self.configure_thermal_substeps(dt)
        for sub in range(self.last_substeps):
            self._fvm_substep(dt/self.last_substeps)
        self.step_id += 1

    @ti.kernel
    def _flush_heat_ledgers(self):
        # Reduction only at diagnostics/checkpoint, never inside a heat substep.
        for n in self.thermal_ledger:
            q = self.thermal_ledger[n]
            self.Qlo[None] += q[0]
            self.Qhi[None] += q[1]
            self.Qint[None] += q[2]
            self.Qadv_lo[None] += q[3]
            self.Qadv_hi[None] += q[4]
            self.thermal_ledger[n] = ti.Vector.zero(ti.f64, 5)

    def flush_heat_ledgers(self):
        if self._thermal_optimized:
            self._flush_heat_ledgers()

    def heat_totals(self):
        self.flush_heat_ledgers()
        return np.array([self.Qlo[None], self.Qhi[None], self.Qint[None]], dtype=np.float64)

    @ti.kernel
    def _thermal_report_kernel(self):
        for j in self.report_sum:
            self.report_sum[j] = 0.0
        for I in ti.grouped(self.report_z):
            self.report_z[I] = 0.0
        self.report_minT[None] = ti.cast(self.rho_T[0, 0, 0], ti.f64)
        self.report_maxT[None] = ti.cast(self.rho_T[0, 0, 0], ti.f64)
        self.report_minF[None] = ti.cast(self.rho_fl[0, 0, 0], ti.f64)
        self.report_maxF[None] = ti.cast(self.rho_fl[0, 0, 0], ti.f64)
        self.report_invalid[None] = 0
        for I in ti.grouped(self.solid):
            t = ti.cast(self.rho_T[I], ti.f64)
            f = ti.cast(self.rho_fl[I], ti.f64)
            h = ti.cast(self.rho_H[I], ti.f64)
            if ti.math.isnan(t) or ti.math.isinf(t) or ti.math.isnan(f) or ti.math.isinf(f) or ti.math.isnan(h) or ti.math.isinf(h):
                ti.atomic_or(self.report_invalid[None], 1)
            ti.atomic_min(self.report_minT[None], t)
            ti.atomic_max(self.report_maxT[None], t)
            ti.atomic_min(self.report_minF[None], f)
            ti.atomic_max(self.report_maxF[None], f)
            self.report_sum[0] += h
            self.report_sum[1] += t
            self.report_z[I[2], 0] += t
            if self.solid[I] == 0:
                self.report_sum[2] += t
                self.report_sum[4] += f
                self.report_z[I[2], 1] += t
                self.report_z[I[2], 3] += f
            else:
                self.report_sum[3] += t
                self.report_z[I[2], 2] += t
            if ti.static(self.bc_mode[5] == 1):
                if I[2] == self.nz - 1:
                    q = 2.0 * ti.cast(self.k_field[I], ti.f64) * (ti.cast(self.bc_temperature[5], ti.f64) - t) / self.dx
                    if self.solid[I] == 0:
                        self.report_sum[6] += q
                    else:
                        self.report_sum[5] += q
            if ti.static(self.bc_mode[4] == 1):
                if I[2] == 0:
                    self.report_sum[7] += 2.0 * ti.cast(self.k_field[I], ti.f64) * (ti.cast(self.bc_temperature[4], ti.f64) - t) / self.dx

    def get_thermal_report(self):
        """All existing bulk and z-profile metrics without full-volume D2H copies."""
        self._thermal_report_kernel()
        if int(self.report_invalid[None]):
            raise FloatingPointError('Nonfinite T, liquid fraction or H')
        a = self.report_sum.to_numpy()
        z = self.report_z.to_numpy()
        nxy = self.nx * self.ny
        pores = self._report_z_pore
        profile = []
        for k in range(self.nz):
            p = int(pores[k])
            r = nxy - p
            profile.append((k, float(z[k,0]/nxy), float(z[k,1]/p) if p else None,
                            float(z[k,2]/r) if r else None, float(z[k,3]/p) if p else None))
        return dict(H=float(a[0]), mean_T_all=float(a[1]/(nxy*self.nz)),
                    mean_T_pore=float(a[2]/self.n_fluid),
                    mean_T_rock=float(a[3]/(nxy*self.nz-self.n_fluid)) if nxy*self.nz>self.n_fluid else None,
                    liquid=float(a[4]), q_top_rock=float(a[5]), q_top_pore=float(a[6]), q_bottom_in=float(a[7]),
                    Tmin=float(self.report_minT[None]), Tmax=float(self.report_maxT[None]),
                    Fmin=float(self.report_minF[None]), Fmax=float(self.report_maxF[None]), profile=profile)

    def get_T_minmax(self):
        T = self.rho_T.to_numpy()
        return float(T.min()), float(T.max())

    def get_T_mean(self):
        return float(self.rho_T.to_numpy()[self._rock == 0].mean(dtype=np.float64))

    def get_total_internal_energy(self):
        return float(self.rho_H.to_numpy().sum(dtype=np.float64))

    def get_z_mean_temperature(self):
        T = self.rho_T.to_numpy()
        pore = self._rock == 0
        cnt = pore.sum(axis=(0,1))
        mean = np.full(self.nz, np.nan)
        np.divide(np.where(pore,T,0.0).sum(axis=(0,1),dtype=np.float64),cnt,out=mean,where=cnt>0)
        return mean, cnt

    def get_z_layer_liquid_fraction(self):
        f = self.rho_fl.to_numpy()
        pore = self._rock == 0
        cnt = pore.sum(axis=(0,1))
        mean = np.full(self.nz, np.nan)
        np.divide(np.where(pore,f,0.0).sum(axis=(0,1),dtype=np.float64),cnt,out=mean,where=cnt>0)
        return mean

    def get_saturation(self):
        return float(self.rho_fl.to_numpy()[self._rock == 0].mean(dtype=np.float64))

    def get_energy_summary(self):
        H = self.get_total_internal_energy()
        fl = self.get_saturation()
        qlo, qhi, qint = self.heat_totals()
        err = H-self.initial_H-qlo-qhi
        return {'total_H_LU': H, 'initial_H_LU': self.initial_H,
                'sensible_H_LU': H-self.Lt*fl*self.n_fluid,
                'remaining_latent_LU': self.Lt*(1.0-fl)*self.n_fluid,
                'latent_absorbed_LU': self.Lt*(fl*self.n_fluid-self.initial_liquid_volume),
                'cumulative_Q_lower_LU': qlo, 'cumulative_Q_upper_LU': qhi,
                'cumulative_solid_to_pore_LU': qint,
                'cumulative_advective_lower_LU': float(self.Qadv_lo[None]),
                'cumulative_advective_upper_LU': float(self.Qadv_hi[None]),
                'energy_residual_absolute': err,
                'energy_residual': err/max(abs(qlo)+abs(qhi),1.e-30),
                'thermal_substeps': self.last_substeps}

    def get_mass_summary(self):
        mass = self.get_total_mass()
        exchange = float(self.mass_boundary_cumulative[None])
        return {'mass_domain': mass, 'mass_boundary_cumulative': exchange,
                'mass_balance_error': mass-self.initial_mass-exchange,
                'mass_balance_error_rel': (mass-self.initial_mass-exchange)/self.initial_mass}

    def _checkpoint_signature(self):
        import hashlib
        return repr((self.shape, hashlib.sha256(self._rock.tobytes()).hexdigest(),
                     self.niu, self.rho0, self.fx, self.fy, self.fz,
                     self.gravity, self.buoyancy_parameter, self.ref_T,
                     self.cs, self.cl, self.cr, self.ks, self.kl, self.kr,
                     self.L, self.Ts, self.Tl, self._flow_bcs, self._thermal_bcs,
                     self._thermal_method, self._thermal_precision, self.projection,
                     self.harmonic_phase_conductivity, self.wall_buoyancy,
                     self.mrt_optimized, self.fo_safety, self.tvd, self.dx))

    def save_checkpoint(self, step, file_path=None):
        """Optional explicit restart file; main_thaw.py never calls this method."""
        if file_path is None:
            file_path = os.path.join(self.output_path, f'{self.output_name}checkpoint_{step:09d}.npz')
        self.flush_heat_ledgers()
        state = dict(signature=np.array(self._checkpoint_signature()),
                     step_id=np.array(self.step_id), H=self.rho_H.to_numpy(),
                     rho=self.rho.to_numpy(), v=self.v.to_numpy(), force=self.forcexyz.to_numpy(),
                     initial_H=np.array(self.initial_H), initial_mass=np.array(self.initial_mass),
                     initial_liquid_volume=np.array(self.initial_liquid_volume),
                     Q=np.array([self.Qlo[None], self.Qhi[None], self.Qint[None],
                                 self.Qadv_lo[None], self.Qadv_hi[None]]),
                     mass_boundary=np.array(self.mass_boundary_cumulative[None]))
        if self._has_flow:
            state.update(f=self.f.to_numpy(), F=self.F.to_numpy(), was_liquid=self.was_liquid.to_numpy())
        if self.projection:
            state.update(phi=self.phi.to_numpy())
        np.savez_compressed(file_path, **state)
        return file_path

    def load_checkpoint(self, file_path):
        """Call after init_solute_simulation, with identical geometry and settings."""
        with np.load(file_path, allow_pickle=False) as data:
            if str(data['signature']) != self._checkpoint_signature():
                raise ValueError('Checkpoint geometry or parameters do not match')
            self.rho_H.from_numpy(data['H'])
            self.rho.from_numpy(data['rho'])
            self.v.from_numpy(data['v'])
            self.forcexyz.from_numpy(data['force'])
            self.pressure.from_numpy(np.asarray(data['rho']*self.cs2, dtype=np.float32))
            if self._has_flow:
                self.f.from_numpy(data['f'])
                self.F.from_numpy(data['F'])
                self.was_liquid.from_numpy(data['was_liquid'])
            if self.projection:
                self.phi.from_numpy(data['phi'])
            self.step_id = int(data['step_id'])
            self.initial_H = float(data['initial_H'])
            self.initial_mass = float(data['initial_mass'])
            self.initial_liquid_volume = float(data['initial_liquid_volume'])
            for field, value in zip((self.Qlo,self.Qhi,self.Qint,self.Qadv_lo,self.Qadv_hi), data['Q']):
                field[None] = float(value)
            self.mass_boundary_cumulative[None] = float(data['mass_boundary'])
        if self._thermal_optimized:
            self.thermal_ledger.fill(0.0)
        self.recover_thermal_material_fields(self.rho_H, True)
        if self._has_flow:
            self.build_faces()
        return self.step_id

    def export_VTK(self, n):
        os.makedirs(self.output_path, exist_ok=True)
        file_path = os.path.join(self.output_path, f'{self.output_name}{n:09d}')
        cell_data = self.get_flow_fields()
        temperature = np.ascontiguousarray(self.rho_T.to_numpy())
        cell_data.update({
            'Temperature': temperature,
            'temperature': temperature,
            'Solid_Liquid': np.ascontiguousarray(self.rho_fl.to_numpy()),
            'Enthalpy': np.ascontiguousarray(self.rho_H.to_numpy()),
            'k_field': np.ascontiguousarray(self.k_field.to_numpy()),
            'rhocv_field': np.ascontiguousarray(self.rhocv_field.to_numpy()),
        })
        return gridToVTK(file_path, self.x, self.y, self.z, cellData=cell_data)