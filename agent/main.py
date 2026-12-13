"""Agente saliente sin intérprete remoto."""

import json
import os
import platform
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import psutil as ps


def run(args, timeout=8):
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        errors="replace",
        check=True,
        timeout=timeout,
    ).stdout.strip()


def optional(f):
    try:
        return f()
    except Exception:
        return None


def numbers(s):
    return [float(n) for n in s.split(",")]


def docker():
    rows = [
        json.loads(line)
        for line in run(["docker", "ps", "-a", "--format", "json"]).splitlines()
    ]
    stats = {
        r["Name"]: r
        for r in map(
            json.loads,
            run(["docker", "stats", "--no-stream", "--format", "json"]).splitlines(),
        )
    }
    return {
        r["Names"]: {
            "state": r["State"],
            "cpu": stats.get(r["Names"], {}).get("CPUPerc"),
            "ram": stats.get(r["Names"], {}).get("MemUsage"),
        }
        for r in rows
    }


def health(url):
    start = time.monotonic()
    try:
        r = httpx.get(url, timeout=4)
        return {
            "ok": r.status_code < 400,
            "ms": round((time.monotonic() - start) * 1000),
            "status": r.status_code,
        }
    except httpx.HTTPError:
        return {"ok": False, "ms": None}


def marker(path):
    f = Path(path)
    return {"time": int(f.stat().st_mtime), "ok": f.read_text().strip() == "OK"}


def services():
    if os.name == "nt":
        return [
            s.name() for s in ps.win_service_iter() if optional(s.status) == "running"
        ]
    return [
        l.split()[0]
        for l in run(
            [
                "systemctl",
                "list-units",
                "--type=service",
                "--state=running",
                "--no-legend",
                "--plain",
            ]
        ).splitlines()
        if l.strip()
    ]


def smart(dev):
    p = subprocess.run(["smartctl", "-j", "-H", dev], capture_output=True, timeout=6)
    return json.loads(p.stdout)["smart_status"]["passed"]


def gpu():
    return numbers(
        run(
            [
                "nvidia-smi",
                "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu",
                "--format=csv,noheader,nounits",
                "-i",
                "0",
            ]
        )
    )


def cpu_temp():
    return max(
        t.current
        for k, v in ps.sensors_temperatures().items()
        if k in ("coretemp", "k10temp", "cpu_thermal", "zenpower", "cpu-thermal")
        for t in v
    )


def vms(cfg):
    r = httpx.get(
        cfg["proxmox"] + "/api2/json/cluster/resources?type=vm",
        headers={"Authorization": "PVEAPIToken=" + os.environ["PVE_TOKEN"]},
        timeout=5,
    )
    r.raise_for_status()
    return {str(v["vmid"]): v["status"] for v in r.json()["data"]}


class Collector:
    def __init__(self):
        self.last = None
        ps.cpu_percent()

    def read(self, c):
        ram = ps.virtual_memory()
        disk = ps.disk_usage(c.get("disk", os.path.abspath(os.sep)))
        net = ps.net_io_counters()
        io = ps.disk_io_counters()
        t = time.monotonic()
        vals = [
            net.bytes_recv,
            net.bytes_sent,
            io.read_bytes if io else None,
            io.write_bytes if io else None,
        ]
        rates = {}
        for i, key in enumerate(["down", "up", "read", "write"]):
            rates[key] = (
                round((vals[i] - self.last[1][i]) / (t - self.last[0]))
                if self.last
                and vals[i] is not None
                and self.last[1][i] is not None
                and vals[i] >= self.last[1][i]
                else None
            )
        self.last = t, vals
        graphics = optional(gpu) or [None] * 4
        processes = [p.info for p in ps.process_iter(["pid", "name", "memory_percent"])]
        updates = optional(
            lambda: run(["apt", "list", "--upgradable"]).splitlines()[1:]
        )
        logs = (
            optional(
                lambda: run(
                    [
                        "journalctl",
                        "-q",
                        "--since=-5min",
                        "-p",
                        "err",
                        "-n",
                        "100",
                        "--no-pager",
                    ]
                ).splitlines()
            )
            if c.get("journal")
            else None
        )
        return dict(
            **rates,
            os=platform.platform(),
            arch=platform.machine(),
            cores=ps.cpu_count(),
            cpu=ps.cpu_percent(interval=0.2),
            ram=ram.percent,
            ram_total=ram.total,
            ram_free=ram.available,
            disk=disk.percent,
            disk_total=disk.total,
            disk_free=disk.free,
            temp=optional(cpu_temp),
            gpu=graphics[0],
            vram_mib=graphics[1],
            vram_total_mib=graphics[2],
            gpu_temp=graphics[3],
            load=optional(os.getloadavg),
            uptime=int(time.time() - ps.boot_time()),
            process_count=len(processes),
            processes=sorted(
                processes, key=lambda p: p["memory_percent"] or 0, reverse=True
            )[:30],
            services=optional(services),
            containers=optional(docker) if c.get("docker") else None,
            vms=optional(lambda: vms(c)) if c.get("proxmox") else None,
            smart={d: optional(lambda: smart(d)) for d in c.get("smart", [])},
            web={k: health(v) for k, v in c.get("web", {}).items()},
            backups={
                k: optional(lambda: marker(v)) for k, v in c.get("backups", {}).items()
            },
            updates=len(updates) if updates is not None else None,
            errors=len(logs) if logs is not None else None,
            power=optional(lambda: float(Path(c["power_uw"]).read_text()) / 1e6),
            actions=list(c.get("actions", {})),
        )


def execute(c, j):
    try:
        spec = c.get("actions", {})[j["action"]]
        if isinstance(spec, dict):
            mac = bytes.fromhex(spec["wol"].replace(":", ""))
            if len(mac) != 6:
                raise ValueError()
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                sock.sendto(b"\xff" * 6 + mac * 16, ("<broadcast>", 9))
            out = "Paquete enviado"
        else:
            if not isinstance(spec, list) or not os.path.isabs(spec[0]):
                raise ValueError()
            out = run(spec, 300)
        return dict(id=j["id"], ok=True, output=out[-8000:])
    except Exception as e:
        return dict(id=j["id"], ok=False, output=type(e).__name__)


def main(path):
    c = json.loads(path.read_text())
    if __package__:
        from .actions import actions
    else:
        from actions import actions
    url = c["url"].rstrip("/") + "/api/agent/"
    if not url.startswith("https://"):
        raise ValueError("Se requiere HTTPS")
    with httpx.Client(timeout=30, follow_redirects=False) as client:
        if "token" not in c:
            import getpass

            r = client.post(
                url + "pair",
                headers={
                    "Authorization": "Bearer "
                    + getpass.getpass("Código de vinculación: ")
                },
            )
            r.raise_for_status()
            c.update(r.json())
            path.chmod(0o600)
            path.write_text(json.dumps(c, indent=2))
        c["actions"] = actions(c)
        collector = Collector()
        results = []
        while True:
            try:
                r = client.post(
                    url + "report",
                    headers={"Authorization": "Bearer " + c["token"]},
                    json=dict(metrics=collector.read(c), results=results),
                )
                if r.status_code == 403:
                    sys.exit("Token revocado")
                r.raise_for_status()
                results = [execute(c, j) for j in r.json()]
            except Exception as e:
                print(type(e).__name__, flush=True)
            time.sleep(max(5, c.get("interval", 45)))


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "agent.json"))
