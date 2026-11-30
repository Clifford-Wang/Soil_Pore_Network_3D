# -*- coding: utf-8 -*-
"""Private Windows executable entrypoint. Never publish this file."""
import configparser
import hashlib
import hmac
import json
import os
import sys
import time
from pathlib import Path

APP = "SoilLBM_FVM_Melting"
TRIAL_SECONDS = 72 * 3600
SECRET = b"SoilLBM-FVM-trial-v1-independent-local-storage-2026"

def trial_guard():
    if os.name != "nt":
        raise RuntimeError("This distribution runs on Windows only")
    import winreg
    root = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Soil_LBM" / "Trial"
    root.mkdir(parents=True, exist_ok=True)
    state_file = root / "fvm_melting_state.dat"
    regpath = r"Software\Soil_LBM\Trials\FVM_Melting"
    now = int(time.time())
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, regpath, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
            try:
                started = int(winreg.QueryValueEx(key, "FirstRunUTC")[0])
                latest = int(winreg.QueryValueEx(key, "LastRunUTC")[0])
            except FileNotFoundError:
                if state_file.exists():
                    raise RuntimeError("Trial record is inconsistent. Contact the publisher.")
                started = latest = now
                winreg.SetValueEx(key, "FirstRunUTC", 0, winreg.REG_SZ, str(started))
            if now + 300 < latest:
                raise RuntimeError("System clock was moved backward; trial is unavailable.")
            if now - started >= TRIAL_SECONDS:
                raise RuntimeError("The 72-hour trial has expired.")
            if state_file.exists():
                p = json.loads(state_file.read_text(encoding="utf-8"))
                payload = f"{p['first']}:{p['last']}".encode()
                tag = hmac.new(SECRET, payload, hashlib.sha256).hexdigest()
                if not hmac.compare_digest(p.get("tag",""), tag) or p["first"] != started:
                    raise RuntimeError("Trial record integrity check failed.")
                if now + 300 < int(p["last"]):
                    raise RuntimeError("System clock was moved backward.")
            winreg.SetValueEx(key, "LastRunUTC", 0, winreg.REG_SZ, str(now))
            payload = f"{started}:{now}".encode()
            tmp = state_file.with_suffix(".tmp")
            tmp.write_text(json.dumps({"first": started, "last": now,
                "tag": hmac.new(SECRET, payload, hashlib.sha256).hexdigest()}), encoding="utf-8")
            os.replace(tmp, state_file)
            print(f"[Trial] Remaining: {(TRIAL_SECONDS - (now-started))/3600:.2f} hours", flush=True)
    except OSError as exc:
        raise RuntimeError(f"Could not initialize trial data: {exc}") from exc

def start():
    trial_guard()
    if "--license-check" in sys.argv:
        return
    import taichi as ti
    # Taichi requires retrievable Python source for JIT compilation.
    # Embed modules as EXE data and load from the private runtime extraction folder.
    if getattr(sys, "frozen", False):
        import importlib.util
        code_dir = Path(sys._MEIPASS) / "private_src"
        for module_name in ("MRT", "Thermal", "main_thaw"):
            source = code_dir / (module_name + ".py")
            if not source.is_file():
                raise RuntimeError("Embedded Taichi kernel source is missing")
            spec = importlib.util.spec_from_file_location(module_name, source)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = mod
            spec.loader.exec_module(mod)
        main = sys.modules["main_thaw"]
    else:
        import main_thaw as main
    base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    config_file = base / "config_fvm.ini"
    if len(sys.argv) >= 3 and sys.argv[1] == "--config":
        config_file = Path(sys.argv[2]).resolve()
    cfg = configparser.ConfigParser(interpolation=None)
    if not config_file.is_file():
        raise FileNotFoundError(f"Required configuration: {config_file}")
    cfg.read(config_file, encoding="utf-8-sig")
    def pathval(section, key, default):
        p = Path(cfg.get(section, key, fallback=default))
        return p if p.is_absolute() else (config_file.parent / p).resolve()
    main.sample_dir = pathval("Data", "sample_dir", "input")
    main.root_output_dir = pathval("Data", "output_dir", "output")
    main.NX = cfg.getint("Grid", "nx", fallback=200)
    main.NY = cfg.getint("Grid", "ny", fallback=200)
    main.NZ = cfg.getint("Grid", "nz", fallback=200)
    main.Total_time_step = cfg.getint("Solver", "steps", fallback=500000)
    main.vtk_output_frequency = cfg.getint("Solver", "vtr_every", fallback=5000)
    main.Calculation_results_output_frequency = cfg.getint("Solver", "log_every", fallback=500)
    excluded = cfg.get("Solver", "exclude_samples", fallback="").strip()
    main.EXCLUDE_SAMPLES = tuple(int(t) for t in excluded.split(",") if t.strip())
    method = cfg.get("Solver", "thermal_method", fallback="euler").lower()
    if method not in ("euler", "rk3"):
        raise ValueError("thermal_method must be euler or rk3")
    device = cfg.get("Solver", "device", fallback="cuda").lower()
    if device not in ("cpu", "cuda"):
        raise ValueError("device must be cpu or cuda")
    nthreads = cfg.getint("Solver", "cpu_threads", fallback=0)
    original_init = ti.init
    def selected_init(*args, **kwargs):
        kwargs["arch"] = ti.cpu if device == "cpu" else ti.cuda
        if device == "cpu":
            kwargs.pop("device_memory_fraction", None)
            if nthreads > 0:
                kwargs["cpu_max_num_threads"] = nthreads
        return original_init(*args, **kwargs)
    ti.init = selected_init
    original_configure = main.configure_solver
    def configure(solver):
        original_configure(solver)
        solver.set_thermal_method(method)
        for section, key, setter, conv in [
            ("Flow", "gravity", "set_gravity", float),
            ("Flow", "buoyancy_beta", "set_buoyancy_parameter", float),
            ("Flow", "viscosity", "set_viscosity", float),
            ("Flow", "reference_temperature", "set_ref_T", float),
            ("Thermal", "top_temperature", "set_bc_constant_temperature_z_right", float),
            ("Thermal", "bottom_temperature", "set_bc_constant_temperature_z_left", float),
            ("Thermal", "latent_heat", "set_latent_heat", float),
            ("Thermal", "cp_water", "set_specific_heat_liquid", float),
            ("Thermal", "cp_ice", "set_specific_heat_solid", float),
            ("Thermal", "cp_rock", "set_specific_heat_rock", float),
            ("Thermal", "alpha_water", "set_liquid_thermal_diffusivity", float),
            ("Thermal", "alpha_ice", "set_solid_thermal_diffusivity", float),
            ("Thermal", "alpha_rock", "set_rock_thermal_diffusivity", float),
            ("Thermal", "solidus", "set_solidus_temperature", float),
            ("Thermal", "liquidus", "set_liquidus_temperature", float)
        ]:
            if cfg.has_option(section, key):
                getattr(solver, setter)(conv(cfg.get(section, key)))
    main.configure_solver = configure
    print(f"[FVM] MRT / FVM / {method.upper()} / TVD | {device}", flush=True)
    main.main()

if __name__ == "__main__":
    try:
        start()
    except Exception as e:
        print(f"[FVM ERROR] {type(e).__name__}: {e}", file=sys.stderr, flush=True)
        raise
