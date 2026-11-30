# -*- coding: utf-8 -*-
"""Single-phase D3Q19 MRT; adapted from the supplied MRT.py (Shan-Chen).
Only pore cells carry populations. Fixed geometric pull-neighbor table.
No EOS, pseudopotential, adsorption, velocity cap or density clipping.
"""
import os
import numpy as np
import taichi as ti
from pyevtk.hl import gridToVTK


@ti.data_oriented
class LB3D_Solver_Single_Phase:
    def __init__(self, nx, ny, nz, n_fluid):
        self.nx = int(nx)
        self.ny = int(ny)
        self.nz = int(nz)
        self.shape = (self.nx, self.ny, self.nz)
        self.n_fluid = int(n_fluid)
        self.output_name = 'simulation_output'
        self.output_path = '.'
        self.q = 19
        self.cs2 = 1.0 / 3.0
        self.rho0 = 1.0
        self.niu = 0.1
        self.tau_f = 3.0 * self.niu + 0.5
        self.fx, self.fy, self.fz = 0.0, 0.0, 0.0
        self.gravity = 0.0
        self.buoyancy_parameter = 0.0
        self.ref_T = 0.0
        self.wall_buoyancy = False
        self.mrt_optimized = True
        self.flow_fused = True
        self._flow_bcs = [(0, 1.0, (0.0, 0.0, 0.0)) for _ in range(6)]
        self._initialized = False
        e_np = np.array([
            [0, 0, 0],
            [1, 0, 0], [-1, 0, 0],
            [0, 1, 0], [0, -1, 0],
            [0, 0, 1], [0, 0, -1],
            [1, 1, 0], [-1, -1, 0],
            [1, -1, 0], [-1, 1, 0],
            [1, 0, 1], [-1, 0, -1],
            [1, 0, -1], [-1, 0, 1],
            [0, 1, 1], [0, -1, -1],
            [0, 1, -1], [0, -1, 1],
        ], dtype=np.int32)
        w_np = np.array([
            1.0 / 3.0,
            1.0 / 18.0, 1.0 / 18.0,
            1.0 / 18.0, 1.0 / 18.0,
            1.0 / 18.0, 1.0 / 18.0,
            1.0 / 36.0, 1.0 / 36.0,
            1.0 / 36.0, 1.0 / 36.0,
            1.0 / 36.0, 1.0 / 36.0,
            1.0 / 36.0, 1.0 / 36.0,
            1.0 / 36.0, 1.0 / 36.0,
            1.0 / 36.0, 1.0 / 36.0,
        ], dtype=np.float32)
        opp_np = np.array([
            0,
            2, 1, 4, 3, 6, 5, 8, 7,
            10, 9, 12, 11, 14, 13, 16, 15, 18, 17
        ], dtype=np.int32)
        self.e = ti.Vector.field(3, dtype=ti.i32, shape=self.q)
        self.w = ti.field(dtype=ti.f32, shape=self.q)
        self.oppo = ti.field(dtype=ti.i32, shape=self.q)
        self.e.from_numpy(e_np)
        self.e_np = e_np
        self.w.from_numpy(w_np)
        self.oppo.from_numpy(opp_np)
        self.M = ti.field(ti.f32, shape=(19, 19))
        self.M_inv = ti.field(ti.f32, shape=(19, 19))
        self.S = ti.field(ti.f32, shape=19)
        M_np = np.array(
            [[1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
             [-30.0, -11.0, -11.0, -11.0, -11.0, -11.0, -11.0, 8.0, 8.0, 8.0, 8.0, 8.0, 8.0, 8.0, 8.0, 8.0, 8.0, 8.0,
              8.0],
             [12.0, -4.0, -4.0, -4.0, -4.0, -4.0, -4.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
             [0.0, 1.0, -1.0, 0.0, 0.0, 0.0, 0.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 0.0, 0.0, 0.0, 0.0],
             [0.0, -4.0, 4.0, 0.0, 0.0, 0.0, 0.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 0.0, 0.0, 0.0, 0.0],
             [0.0, 0.0, 0.0, 1.0, -1.0, 0.0, 0.0, 1.0, 1.0, -1.0, -1.0, 0.0, 0.0, 0.0, 0.0, 1.0, -1.0, 1.0, -1.0],
             [0.0, 0.0, 0.0, -4.0, 4.0, 0.0, 0.0, 1.0, 1.0, -1.0, -1.0, 0.0, 0.0, 0.0, 0.0, 1.0, -1.0, 1.0, -1.0],
             [0.0, 0.0, 0.0, 0.0, 0.0, 1.0, -1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, -1.0, -1.0, 1.0, 1.0, -1.0, -1.0],
             [0.0, 0.0, 0.0, 0.0, 0.0, -4.0, 4.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, -1.0, -1.0, 1.0, 1.0, -1.0, -1.0],
             [0.0, 2.0, 2.0, -1.0, -1.0, -1.0, -1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, -2.0, -2.0, -2.0, -2.0],
             [0.0, -4.0, -4.0, 2.0, 2.0, 2.0, 2.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, -2.0, -2.0, -2.0, -2.0],
             [0.0, 0.0, 0.0, 1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0, 1.0, -1.0, -1.0, -1.0, -1.0, 0.0, 0.0, 0.0, 0.0],
             [0.0, 0.0, 0.0, -2.0, -2.0, 2.0, 2.0, 1.0, 1.0, 1.0, 1.0, -1.0, -1.0, -1.0, -1.0, 0.0, 0.0, 0.0, 0.0],
             [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, -1.0, -1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
             [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, -1.0, -1.0, 1.0],
             [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, -1.0, -1.0, 1.0, 0.0, 0.0, 0.0, 0.0],
             [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, -1.0, 1.0, -1.0, -1.0, 1.0, -1.0, 1.0, 0.0, 0.0, 0.0, 0.0],
             [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -1.0, -1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, -1.0, 1.0, -1.0],
             [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, -1.0, -1.0, -1.0, -1.0, 1.0, 1.0]],
            dtype=np.float32)
        M_np_fixed = M_np.copy()
        M_np_fixed[:, [8, 10]] = M_np_fixed[:, [10, 8]]
        M_np_fixed[:, [12, 14]] = M_np_fixed[:, [14, 12]]
        M_np_fixed[:, [16, 18]] = M_np_fixed[:, [18, 16]]
        inv_M_np = np.linalg.inv(M_np_fixed).astype(np.float32)
        self.M_np = M_np_fixed.astype(np.float64)
        self.M_inv_np = np.linalg.inv(self.M_np)
        assert np.linalg.matrix_rank(self.M_np) == 19
        assert np.array_equal(self.M_np[[3, 5, 7]], self.e_np.T)
        self.M.from_numpy(M_np_fixed)
        self.M_inv.from_numpy(inv_M_np)
        self.collision_operator = ti.field(ti.f32, shape=(19, 19))
        self.update_mrt_S()
        self.solid = ti.field(ti.i32, shape=self.shape)
        self.wall = ti.field(ti.i32, shape=self.shape)
        self.grid_to_idx = ti.field(ti.i32, shape=self.shape)
        self.fluid_xyz = ti.Vector.field(3, ti.i32, shape=self.n_fluid)
        self.pore_count = ti.field(ti.i32, shape=())
        self.solid_count = ti.field(ti.i32, shape=())
        self.wall_count = ti.field(ti.i32, shape=())
        self.x = np.arange(self.nx + 1, dtype=np.float32)
        self.y = np.arange(self.ny + 1, dtype=np.float32)
        self.z = np.arange(self.nz + 1, dtype=np.float32)
        self._rock = None
        self._has_flow = False

    def update_mrt_S(self):
        s_v = 1.0 / self.tau_f
        S_diag_np = np.array([
            0.0, 1.19, 1.4, 0.0, 1.2, 0.0, 1.2, 0.0, 1.2,
            s_v, 1.4, s_v, 1.4, s_v, s_v, s_v,
            1.98, 1.98, 1.98
        ], dtype=np.float32)
        self.S.from_numpy(S_diag_np)
        self.S_np = S_diag_np.astype(np.float64)
        self.A_np = self.M_inv_np @ (self.S_np[:, None] * self.M_np)
        self.collision_operator.from_numpy(self.A_np.astype(np.float32))
        # Precompute row coefficients for the optimized static GPU collision.
        # The complete original matrices remain available and are actually used.
        self._collision_coeff = tuple(tuple(float(x) for x in row) for row in self.A_np)

    def set_output_path(self, path):
        self.output_path = path

    def set_output_name(self, name):
        self.output_name = name

    def set_viscosity(self, niu):
        self.niu = float(niu)
        self.tau_f = 3.0 * self.niu + 0.5
        self.update_mrt_S()

    def set_initial_density(self, rho0):
        self.rho0 = float(rho0)

    def set_force(self, force):
        self.fx, self.fy, self.fz = map(float, force)

    def set_gravity(self, v):
        self.gravity = float(v)

    def set_buoyancy_parameter(self, v):
        self.buoyancy_parameter = float(v)

    def set_ref_T(self, v):
        self.ref_T = float(v)

    def _set_flow_face(self, axis, side, kind, value=1.0):
        ix = 2 * axis + side
        if kind == 2:
            vel = tuple((float(v) for v in value))
            if len(vel) != 3:
                raise ValueError('velocity boundary requires 3 components')
            self._flow_bcs[ix] = (2, 1.0, vel)
        else:
            self._flow_bcs[ix] = (kind, float(value) if kind == 1 else 1.0, (0.0, 0.0, 0.0))

    def set_bc_rho_x0(self, rho):
        self._set_flow_face(0, 0, 1, rho)

    def set_bc_rho_x1(self, rho):
        self._set_flow_face(0, 1, 1, rho)

    def set_bc_rho_y0(self, rho):
        self._set_flow_face(1, 0, 1, rho)

    def set_bc_rho_y1(self, rho):
        self._set_flow_face(1, 1, 1, rho)

    def set_bc_rho_z0(self, rho):
        self._set_flow_face(2, 0, 1, rho)

    def set_bc_rho_z1(self, rho):
        self._set_flow_face(2, 1, 1, rho)

    def set_bc_vel_x0(self, v):
        self._set_flow_face(0, 0, 2, v)

    def set_bc_vel_x1(self, v):
        self._set_flow_face(0, 1, 2, v)

    def set_bc_vel_y0(self, v):
        self._set_flow_face(1, 0, 2, v)

    def set_bc_vel_y1(self, v):
        self._set_flow_face(1, 1, 2, v)

    def set_bc_vel_z0(self, v):
        self._set_flow_face(2, 0, 2, v)

    def set_bc_vel_z1(self, v):
        self._set_flow_face(2, 1, 2, v)

    def set_bc_wall_x0(self):
        self._set_flow_face(0, 0, 3)

    def set_bc_wall_x1(self):
        self._set_flow_face(0, 1, 3)

    def set_bc_wall_y0(self):
        self._set_flow_face(1, 0, 3)

    def set_bc_wall_y1(self):
        self._set_flow_face(1, 1, 3)

    def set_bc_wall_z0(self):
        self._set_flow_face(2, 0, 3)

    def set_bc_wall_z1(self):
        self._set_flow_face(2, 1, 3)

    def set_bc_periodic_x(self):
        self._set_flow_face(0, 0, 0)
        self._set_flow_face(0, 1, 0)

    def set_bc_periodic_y(self):
        self._set_flow_face(1, 0, 0)
        self._set_flow_face(1, 1, 0)

    def set_bc_periodic_z(self):
        self._set_flow_face(2, 0, 0)
        self._set_flow_face(2, 1, 0)

    def set_periodic_z(self, enable=True):
        if enable:
            self.set_bc_periodic_z()
        else:
            self.set_bc_wall_z0()
            self.set_bc_wall_z1()

    def set_wall_buoyancy(self, enable):
        self.wall_buoyancy = bool(enable)

    def set_mrt_optimized(self, enable):
        self.mrt_optimized = bool(enable)

    def set_flow_fused(self, enable=True):
        self.flow_fused = bool(enable)

    def init_geo(self, filename):
        raw = np.load(filename, allow_pickle=False) if str(filename).lower().endswith('.npy') else np.loadtxt(filename)
        self.init_geo_from_numpy(raw.reshape(self.shape, order='F') if raw.shape != self.shape else raw)

    def init_geo_from_numpy(self, solid_geo_np):
        if solid_geo_np.shape != self.shape:
            raise ValueError('Geometry dimensions do not match the simulation domain')
        solid_np = np.ascontiguousarray(solid_geo_np != 0, dtype=np.int32)
        fluid_coords = np.argwhere(solid_np == 0).astype(np.int32)
        if len(fluid_coords) != self.n_fluid:
            raise ValueError(f'Pore count: expected {self.n_fluid}, found {len(fluid_coords)}')
        self._rock = solid_np
        self.solid.from_numpy(solid_np)
        self.fluid_xyz.from_numpy(fluid_coords)
        grid_to_idx_np = np.full(self.shape, -1, dtype=np.int32)
        grid_to_idx_np[tuple(fluid_coords.T)] = np.arange(self.n_fluid, dtype=np.int32)
        self.grid_to_idx.from_numpy(grid_to_idx_np)
        self._fluid_coords = fluid_coords

    def init_simulation(self, enable_flow=True):
        if self._rock is None:
            raise RuntimeError('Call init_geo_from_numpy first')
        self._has_flow = bool(enable_flow)
        self.bc_kind = tuple(int(x[0]) for x in self._flow_bcs)
        self.bc_rho = tuple(float(x[1]) for x in self._flow_bcs)
        self.bc_vel = tuple(tuple(float(v) for v in x[2]) for x in self._flow_bcs)
        self.flow_periodic = tuple(self.bc_kind[2*d] == 0 for d in range(3))
        for d in range(3):
            if (self.bc_kind[2*d] == 0) != (self.bc_kind[2*d+1] == 0):
                raise ValueError('Periodic flow boundary must be paired')
        self.has_open_bc = any(k in (1, 2) for k in self.bc_kind)
        self.exclude_z_buoyancy = not self.wall_buoyancy and not self.flow_periodic[2]
        self.v = ti.Vector.field(3, ti.f32, shape=self.n_fluid)
        self.rho = ti.field(ti.f32, shape=self.n_fluid)
        self.forcexyz = ti.Vector.field(3, ti.f32, shape=self.n_fluid)
        self.pressure = ti.field(ti.f32, shape=self.n_fluid)
        self.mass_boundary_cumulative = ti.field(ti.f64, shape=())
        self.mass_boundary_cumulative[None] = 0.0
        self.max_u = ti.field(ti.f32, shape=())
        self.max_drho = ti.field(ti.f32, shape=())
        self.mass = ti.field(ti.f64, shape=())
        self.v.fill(0.0)
        self.forcexyz.fill(0.0)
        self.rho.fill(self.rho0)
        self.pressure.fill(self.rho0*self.cs2)
        if self.has_open_bc:
            self.bc_velocity_snapshot = ti.Vector.field(3, ti.f32, shape=self.n_fluid)
        if self._has_flow:
            self.f = ti.Vector.field(self.q, ti.f32, shape=self.n_fluid)
            self.F = ti.Vector.field(self.q, ti.f32, shape=self.n_fluid)
            self.was_liquid = ti.field(ti.i32, shape=self.n_fluid)
            self.pull_nb_list = ti.field(ti.i32, shape=(self.n_fluid, self.q))
            self.build_neighbor_lists()
            self.sync_initial_state_after_rho_import()
        self.mark_solid_surface()
        self.update_geometry_statistics()
        self._initialized = True

    @ti.kernel
    def build_neighbor_lists(self):
        for idx in range(self.n_fluid):
            site = self.fluid_xyz[idx]
            for q in ti.static(range(19)):
                source = site - self.e[q]
                valid = True
                for d in ti.static(range(3)):
                    if ti.static(self.flow_periodic[d]):
                        source[d] = (source[d] + ti.static(self.shape[d])) % ti.static(self.shape[d])
                    elif source[d] < 0 or source[d] >= ti.static(self.shape[d]):
                        valid = False
                self.pull_nb_list[idx, q] = -1
                if valid:
                    self.pull_nb_list[idx, q] = self.grid_to_idx[source]

    @ti.kernel
    def mark_solid_surface(self):
        for I in ti.grouped(self.solid):
            wall = 0
            if self.solid[I] == 1:
                for q in ti.static(range(1, 19)):
                    J = I + self.e[q]
                    valid = True
                    for d in ti.static(range(3)):
                        if ti.static(self.flow_periodic[d]):
                            J[d] = (J[d] + ti.static(self.shape[d])) % ti.static(self.shape[d])
                        elif J[d] < 0 or J[d] >= ti.static(self.shape[d]):
                            valid = False
                    if valid:
                        if self.solid[J] == 0:
                            wall = 1
            self.wall[I] = wall

    @ti.kernel
    def update_geometry_statistics(self):
        self.pore_count[None] = 0
        self.solid_count[None] = 0
        self.wall_count[None] = 0
        for I in ti.grouped(self.solid):
            if self.solid[I] == 1:
                self.solid_count[None] += 1
                self.wall_count[None] += self.wall[I]
            else:
                self.pore_count[None] += 1

    def get_geometry_summary(self):
        return {'nx': self.nx, 'ny': self.ny, 'nz': self.nz,
                'pore_nodes': int(self.pore_count[None]),
                'solid_nodes': int(self.solid_count[None]),
                'wall_nodes': int(self.wall_count[None]),
                'porosity': self.n_fluid / np.prod(self.shape)}

    @ti.func
    def feq(self, q, rho_loc, u_loc):
        eu = (
                self.e[q][0] * u_loc[0] +
                self.e[q][1] * u_loc[1] +
                self.e[q][2] * u_loc[2]
        )
        uu = u_loc.dot(u_loc)
        return self.w[q] * rho_loc * (
                1.0 + 3.0 * eu + 4.5 * eu * eu - 1.5 * uu
        )

    @ti.kernel
    def sync_initial_state_after_rho_import(self):
        for idx in range(self.n_fluid):
            u = ti.Vector.zero(ti.f32, 3)
            for q in ti.static(range(19)):
                value = self.feq(q, self.rho[idx], u)
                self.f[idx][q] = value
                self.F[idx][q] = value
            self.was_liquid[idx] = 0

    @ti.func
    def cal_local_force(self, I, rho, temperature, liquid_fraction):
        # Body-force density; only z-buoyancy (not imposed external force)
        # is omitted on the two external z-boundary planes when requested.
        fl = ti.cast(liquid_fraction, ti.f32)
        buoyancy = ti.cast(self.gravity*self.buoyancy_parameter, ti.f32) * (ti.cast(temperature, ti.f32) - ti.cast(self.ref_T, ti.f32))
        if ti.static(self.exclude_z_buoyancy):
            if I[2] == 0 or I[2] == ti.static(self.nz - 1):
                buoyancy = 0.0
        acceleration = ti.Vector([ti.cast(self.fx, ti.f32), ti.cast(self.fy, ti.f32), ti.cast(self.fz, ti.f32) + buoyancy])
        return rho * fl * acceleration

    @ti.func
    def GuoF(self, q, u, force):
        e = ti.cast(self.e[q], ti.f32)
        return self.w[q] * (3.0*(e-u).dot(force) + 9.0*e.dot(u)*e.dot(force))

    @ti.kernel
    def collide_mrt_guo(self, temperature: ti.template(), liquid_fraction: ti.template()):
        for idx in range(self.n_fluid):
            I = self.fluid_xyz[idx]
            fl = ti.cast(liquid_fraction[I], ti.f32)
            if fl > 0.0:
                f = self.f[idx]
                rho_loc = f.sum()
                momentum = ti.Vector.zero(ti.f32, 3)
                for q in ti.static(range(19)):
                    momentum += f[q] * ti.cast(self.e[q], ti.f32)
                force = self.cal_local_force(I, rho_loc, temperature[I], fl)
                u = (momentum + 0.5*force) / rho_loc
                self.forcexyz[idx] = force
                self.was_liquid[idx] = 1
                feq_u = ti.Vector.zero(ti.f32, 19)
                guo = ti.Vector.zero(ti.f32, 19)
                for q in ti.static(range(19)):
                    feq_u[q] = self.feq(q, rho_loc, u)
                    guo[q] = self.GuoF(q, u, force)
                # A = M^{-1} S M; algebraically identical to moment-space Guo forcing.
                delta = f - feq_u + 0.5*guo
                f_star = ti.Vector.zero(ti.f32, 19)
                if ti.static(self.mrt_optimized):
                    for i in ti.static(range(19)):
                        relax = 0.0
                        for j in ti.static(range(19)):
                            relax += ti.cast(ti.static(self._collision_coeff[i][j]), ti.f32)*delta[j]
                        f_star[i] = f[i] + guo[i] - relax
                else:
                    m = ti.Vector.zero(ti.f32, 19)
                    for i in ti.static(range(19)):
                        for j in ti.static(range(19)):
                            m[i] += self.M[i, j]*delta[j]
                        m[i] *= self.S[i]
                    for i in ti.static(range(19)):
                        relax = 0.0
                        for j in ti.static(range(19)):
                            relax += self.M_inv[i, j]*m[j]
                        f_star[i] = f[i] + guo[i] - relax
                # Noble-Torczynski partial solid collision; force acts only
                # in the fluid collision contribution. B follows fl, not clipping.
                B = (1.0-fl)*ti.cast(self.tau_f-0.5, ti.f32)/(fl+ti.cast(self.tau_f-0.5, ti.f32))
                for q in ti.static(range(19)):
                    opposite = self.oppo[q]
                    stationary = f[opposite] + self.w[q]*rho_loc - feq_u[opposite]
                    self.F[idx][q] = (1.0-B)*f_star[q] + B*stationary
            else:
                # Fully frozen pore: physically impermeable. Preserve its density
                # when it freezes; no velocity constraint on any partly liquid cell.
                if self.was_liquid[idx] == 1:
                    rho_loc = self.f[idx].sum()
                    u0 = ti.Vector.zero(ti.f32, 3)
                    for q in ti.static(range(19)):
                        self.f[idx][q] = self.feq(q, rho_loc, u0)
                    self.was_liquid[idx] = 0
                self.forcexyz[idx] = ti.Vector.zero(ti.f32, 3)
                self.v[idx] = ti.Vector.zero(ti.f32, 3)

    @ti.kernel
    def stream_pull_bounceback(self, liquid_fraction: ti.template()):
        for idx in range(self.n_fluid):
            I = self.fluid_xyz[idx]
            if liquid_fraction[I] > 0.0:
                newf = ti.Vector.zero(ti.f32, 19)
                for q in ti.static(range(19)):
                    src = self.pull_nb_list[idx, q]
                    newf[q] = self.F[idx][self.oppo[q]]
                    if src >= 0:
                        if liquid_fraction[self.fluid_xyz[src]] > 0.0:
                            newf[q] = self.F[src][q]
                self.f[idx] = newf

    @ti.kernel
    def stream_pull_and_compute_macro(self, temperature: ti.template(), liquid_fraction: ti.template()):
        # F is read-only here. Each thread owns f/rho/v/force at its destination.
        # This combines the two original kernels without changing the pull rule.
        for idx in range(self.n_fluid):
            I = self.fluid_xyz[idx]
            if liquid_fraction[I] > 0.0:
                newf = ti.Vector.zero(ti.f32, 19)
                for q in ti.static(range(19)):
                    src = self.pull_nb_list[idx, q]
                    newf[q] = self.F[idx][self.oppo[q]]
                    if src >= 0:
                        if liquid_fraction[self.fluid_xyz[src]] > 0.0:
                            newf[q] = self.F[src][q]
                self.f[idx] = newf
                rho_loc = newf.sum()
                momentum = ti.Vector.zero(ti.f32, 3)
                for q in ti.static(range(19)):
                    momentum += newf[q] * ti.cast(self.e[q], ti.f32)
                force = self.cal_local_force(I, rho_loc, temperature[I], liquid_fraction[I])
                self.rho[idx] = rho_loc
                self.pressure[idx] = rho_loc * ti.cast(self.cs2, ti.f32)
                self.forcexyz[idx] = force
                self.v[idx] = (momentum + 0.5 * force) / rho_loc
            else:
                rho_loc = self.f[idx].sum()
                self.rho[idx] = rho_loc
                self.pressure[idx] = rho_loc * ti.cast(self.cs2, ti.f32)
                self.v[idx] = ti.Vector.zero(ti.f32, 3)
                self.forcexyz[idx] = ti.Vector.zero(ti.f32, 3)

    @ti.kernel
    def compute_macro_from_f(self, temperature: ti.template(), liquid_fraction: ti.template()):
        for idx in range(self.n_fluid):
            I = self.fluid_xyz[idx]
            rho_loc = self.f[idx].sum()
            self.rho[idx] = rho_loc
            self.pressure[idx] = rho_loc * ti.cast(self.cs2, ti.f32)
            if liquid_fraction[I] > 0.0:
                momentum = ti.Vector.zero(ti.f32, 3)
                for q in ti.static(range(19)):
                    momentum += self.f[idx][q]*ti.cast(self.e[q], ti.f32)
                force = self.cal_local_force(I, rho_loc, temperature[I], liquid_fraction[I])
                self.forcexyz[idx] = force
                self.v[idx] = (momentum + 0.5*force)/rho_loc
            else:
                self.v[idx] = ti.Vector.zero(ti.f32, 3)
                self.forcexyz[idx] = ti.Vector.zero(ti.f32, 3)

    @ti.kernel
    def snapshot_boundary_velocity(self):
        for idx in range(self.n_fluid):
            self.bc_velocity_snapshot[idx] = self.v[idx]

    @ti.kernel
    def boundary_condition(self, temperature: ti.template(), liquid_fraction: ti.template()):
        # Original Taichi3D equilibrium-replacement style for prescribed rho/u.
        # Wall and periodic faces are handled in the pull table, not overwritten.
        for idx in range(self.n_fluid):
            I = self.fluid_xyz[idx]
            mode = 0
            r = self.rho[idx]
            u = self.v[idx]
            if liquid_fraction[I] > 0.0:
                for d in ti.static(range(3)):
                    for side in ti.static(range(2)):
                        b = ti.static(2*d + side)
                        if ti.static(self.bc_kind[b] == 1 or self.bc_kind[b] == 2):
                            if I[d] == ti.static((self.shape[d]-1)*side):
                                mode = ti.cast(ti.static(self.bc_kind[b]), ti.i32)
                                if ti.static(self.bc_kind[b] == 1):
                                    r = ti.cast(self.bc_rho[b], ti.f32)
                                    J = I
                                    J[d] += ti.static(1-2*side)
                                    if J[d] >= 0 and J[d] < ti.static(self.shape[d]):
                                        n = self.grid_to_idx[J]
                                        if n >= 0:
                                            u = self.bc_velocity_snapshot[n]
                                else:
                                    r = ti.cast(self.rho0, ti.f32)
                                    u = ti.Vector([ti.cast(self.bc_vel[b][0], ti.f32), ti.cast(self.bc_vel[b][1], ti.f32), ti.cast(self.bc_vel[b][2], ti.f32)])
                if mode != 0:
                    mass_before = ti.cast(self.f[idx].sum(), ti.f64)
                    force = self.cal_local_force(I, r, temperature[I], liquid_fraction[I])
                    raw_u = u - 0.5*force/r
                    for q in ti.static(range(19)):
                        self.f[idx][q] = self.feq(q, r, raw_u)
                    self.mass_boundary_cumulative[None] += ti.cast(self.f[idx].sum(), ti.f64) - mass_before
                    self.rho[idx] = r
                    self.pressure[idx] = r*ti.cast(self.cs2, ti.f32)
                    self.v[idx] = u
                    self.forcexyz[idx] = force

    def flow_step(self, temperature, liquid_fraction):
        if self._has_flow:
            self.collide_mrt_guo(temperature, liquid_fraction)
            if self.flow_fused:
                self.stream_pull_and_compute_macro(temperature, liquid_fraction)
            else:
                self.stream_pull_bounceback(liquid_fraction)
                self.compute_macro_from_f(temperature, liquid_fraction)
            if self.has_open_bc:
                self.snapshot_boundary_velocity()
                self.boundary_condition(temperature, liquid_fraction)

    def init_density_from_numpy(self, density):
        density = np.asarray(density, dtype=np.float32)
        if density.shape == self.shape:
            density = density[tuple(self._fluid_coords.T)]
        if density.shape != (self.n_fluid,):
            raise ValueError('Density dimensions do not match the pore geometry')
        if not np.isfinite(density).all() or np.any(density <= 0.0):
            raise ValueError('Initial density must be finite and positive')
        self.rho.from_numpy(density)
        if self._has_flow:
            self.sync_initial_state_after_rho_import()

    def step(self):
        # Standalone single-phase flow (the inherited thermal class overrides step).
        if not self._initialized:
            raise RuntimeError('Call init_simulation first')
        if not hasattr(self, '_single_phase_temperature'):
            self._single_phase_temperature = ti.field(ti.f32, shape=self.shape)
            self._single_phase_fraction = ti.field(ti.f32, shape=self.shape)
            self._single_phase_temperature.fill(self.ref_T)
            self._single_phase_fraction.from_numpy(np.asarray(self._rock == 0, dtype=np.float32))
        self.flow_step(self._single_phase_temperature, self._single_phase_fraction)

    @ti.kernel
    def stats(self):
        self.mass[None] = 0.0
        self.max_u[None] = 0.0
        self.max_drho[None] = 0.0
        for idx in range(self.n_fluid):
            r = ti.cast(self.rho[idx], ti.f64)
            if ti.static(self._has_flow):
                r = ti.cast(0.0, ti.f64)
                for q in ti.static(range(19)):
                    r += ti.cast(self.f[idx][q], ti.f64)
            self.mass[None] += r
            ti.atomic_max(self.max_u[None], self.v[idx].norm())
            ti.atomic_max(self.max_drho[None], ti.cast(ti.abs(r - self.rho0), ti.f32))

    def get_max_v(self):
        self.stats()
        return float(self.max_u[None])

    def get_max_velocity_in_field(self):
        return self.get_max_v()

    def get_total_mass(self):
        self.stats()
        return float(self.mass[None])

    def get_real_pore_mass(self):
        return self.get_total_mass()

    def get_rho_minmax(self):
        rho = self.rho.to_numpy()
        return float(rho.min()), float(rho.max())

    def _dense_scalar(self, field, default=0.0):
        a = np.full(self.shape, default, dtype=np.float32)
        a[tuple(self._fluid_coords.T)] = field.to_numpy()
        return np.ascontiguousarray(a)

    def _dense_vector(self, field):
        a = np.zeros(self.shape + (3,), dtype=np.float32)
        a[tuple(self._fluid_coords.T)] = field.to_numpy()
        return a

    def get_flow_fields(self):
        velocity = self._dense_vector(self.v)
        force = self._dense_vector(self.forcexyz)
        return {'Solid': np.ascontiguousarray(self._rock),
                'Wall': np.ascontiguousarray(self.wall.to_numpy()),
                'rho': self._dense_scalar(self.rho),
                'pressure': self._dense_scalar(self.pressure),
                'vel_mag': np.ascontiguousarray(np.linalg.norm(velocity, axis=-1)),
                'speed': np.ascontiguousarray(np.linalg.norm(velocity, axis=-1)),
                'force_mag': np.ascontiguousarray(np.linalg.norm(force, axis=-1)),
                'ForceMagnitude': np.ascontiguousarray(np.linalg.norm(force, axis=-1)),
                'velocity': tuple(np.ascontiguousarray(velocity[..., d]) for d in range(3)),
                'Force': tuple(np.ascontiguousarray(force[..., d]) for d in range(3))}

    def export_VTK(self, n):
        os.makedirs(self.output_path, exist_ok=True)
        file_path = os.path.join(self.output_path, f'{self.output_name}{n:09d}')
        return gridToVTK(file_path, self.x, self.y, self.z, cellData=self.get_flow_fields())