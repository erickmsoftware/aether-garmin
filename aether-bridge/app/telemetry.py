from __future__ import annotations

import logging
import shutil
import subprocess
from typing import Any

import psutil

logger = logging.getLogger(__name__)


def _read_nvidia_gpus() -> list[dict[str, Any]]:
    if not shutil.which("nvidia-smi"):
        return []
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=index,name,temperature.gpu,utilization.gpu,power.draw,memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=3,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.debug("nvidia-smi unavailable: %s", exc)
        return []

    nodes: list[dict[str, Any]] = []
    for line in out.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 7:
            continue
        try:
            idx = int(parts[0])
            temp = int(float(parts[2])) if parts[2] not in ("N/A", "[N/A]", "") else -1
            util = int(float(parts[3])) if parts[3] not in ("N/A", "[N/A]", "") else 0
            power = int(float(parts[4])) if parts[4] not in ("N/A", "[N/A]", "") else 0
            m_used = float(parts[5]) if parts[5] not in ("N/A", "[N/A]", "") else 0.0
            m_tot = float(parts[6]) if parts[6] not in ("N/A", "[N/A]", "") else 0.0
            mem_pct = round((m_used / m_tot) * 100) if m_tot > 0 else 0
            nodes.append(
                {
                    "name": f"GPU{idx}",
                    "up": True,
                    "temp": temp,
                    "util": util,
                    "mem": mem_pct,
                    "power_w": power,
                }
            )
        except ValueError:
            continue
    return nodes


def collect_telemetry(cluster_name: str, active_model: str, sessions_24h: int) -> dict[str, Any]:
    vm = psutil.virtual_memory()
    mem_total_gb = max(1, round(vm.total / (1024**3)))
    mem_used_gb = round(vm.used / (1024**3))
    mem_pct = round(vm.percent)

    gpu_nodes = _read_nvidia_gpus()
    if gpu_nodes:
        peak_temp = max(n["temp"] for n in gpu_nodes)
        max_util = max(n["util"] for n in gpu_nodes)
        total_w = sum(n.get("power_w", 0) for n in gpu_nodes)
        nodes = [
            {
                "name": n["name"],
                "up": n["up"],
                "temp": n["temp"],
                "util": n["util"],
                "mem": n["mem"],
            }
            for n in gpu_nodes[:4]
        ]
    else:
        cpu_util = round(psutil.cpu_percent(interval=0.05))
        peak_temp = -1
        if hasattr(psutil, "sensors_temperatures"):
            try:
                temps = psutil.sensors_temperatures()
                if temps:
                    vals = [
                        entry.current
                        for arr in temps.values()
                        for entry in arr
                        if entry.current > 0
                    ]
                    if vals:
                        peak_temp = round(max(vals))
            except (AttributeError, OSError, RuntimeError) as exc:
                logger.debug("sensors_temperatures failed: %s", exc)
        max_util = cpu_util
        total_w = 0
        nodes = [
            {
                "name": cluster_name[:8] or "Host",
                "up": True,
                "temp": peak_temp,
                "util": cpu_util,
                "mem": mem_pct,
            }
        ]

    badge = "OK"
    if peak_temp >= 85 or mem_pct >= 95:
        badge = "WARN"

    return {
        "badge": badge,
        "model": active_model,
        "power_w": total_w,
        "gpu_temp": peak_temp,
        "gpu_util": max_util,
        "mem_pct": mem_pct,
        "mem_used_gb": mem_used_gb,
        "mem_total_gb": mem_total_gb,
        "nodes_up": len(nodes),
        "nodes_total": len(nodes),
        "services_up": 1,
        "services_total": 1,
        "sessions_24h": sessions_24h,
        "nodes": nodes,
    }
