"""Traduce opciones locales explícitas a argumentos fijos."""

import os
import re
import shutil


def actions(config):
    mapping = {}

    def add(alias, app, *args):
        path = shutil.which(app)
        if path:
            mapping[alias] = [path, *args]

    for name in config.get("manage_containers", []):
        if re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", name):
            for op in ("start", "stop", "restart"):
                add(f"docker.{op}.{name}", "docker", op, name)
            add(f"docker.logs.{name}", "docker", "logs", "--tail", "40", name)
    for name in config.get("manage_services", []):
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.@-]*", name):
            continue
        for op in ("start", "stop", "restart"):
            if os.name == "nt":
                add(
                    f"service.{op}.{name}",
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    op + "-Service -Name '" + name + "' -ErrorAction Stop",
                )
            else:
                add(f"service.{op}.{name}", "systemctl", op, name)
        if os.name != "nt":
            add(
                f"service.logs.{name}",
                "journalctl",
                "--no-pager",
                "-n",
                "40",
                "-u",
                name,
            )
    for op in config.get("power_actions", []):
        if op not in ("reboot", "poweroff"):
            continue
        if os.name == "nt":
            add(op, "shutdown.exe", "/r" if op == "reboot" else "/s", "/t", "30")
        else:
            add(op, "systemctl", op)
    mapping.update(config.get("actions", {}))
    return mapping
