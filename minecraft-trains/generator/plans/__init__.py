"""Train plans. Each module here (not starting with "_") is one plan and must define:

    PLAN = {"id": str, "title": str, "base": str, "concept": str, "formation": [str, ...]}
    def build(car: str) -> list[Placement]      # car is "car1", "car2", ... in formation order

formation holds one label per car (e.g. "クハ201"); car i+1 is built by build(f"car{i+1}").
build.py discovers the modules, so adding a plan touches no other file.
"""

import importlib
import pkgutil

REQUIRED = ("id", "title", "base", "concept", "formation")


def load_plans():
    plans = []
    for info in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
        if info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{__name__}.{info.name}")
        missing = [k for k in REQUIRED if k not in getattr(module, "PLAN", {})]
        if missing or not callable(getattr(module, "build", None)):
            raise ValueError(f"plan {info.name} lacks {missing or ['build()']}")
        plans.append(module)
    return plans
