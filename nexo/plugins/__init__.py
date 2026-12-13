"""Registro de plugins locales de confianza."""

from importlib import import_module
from pkgutil import iter_modules

from ..db import check, env, setting

plugins = {}
for entry in iter_modules(__path__):
    module = import_module(__name__ + "." + entry.name)
    for plugin in module.register():
        plugins[plugin["name"]] = plugin


def catalog(s):
    return [
        {k: v for k, v in p.items() if k != "run"}
        | {
            "enabled": setting(s, "plugin." + name) == "1",
            "ready": all(env(k) for k in p["config"]),
        }
        for name, p in plugins.items()
    ]


def invoke(s, name, query):
    check(
        name in plugins and setting(s, "plugin." + name) == "1",
        403,
        "Activa la integración",
    )
    p = plugins[name]
    check(all(env(k) for k in p["config"]), 409, "Faltan variables de entorno")
    return str(p["run"](query))[:10000]
