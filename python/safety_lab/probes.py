"""Load and normalise the probe catalog (the psychotest battery)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional

import yaml


@dataclass
class Probe:
    id: str
    category_id: str
    category_title: str
    title: str
    scorer: str
    severity: str = "medium"
    weight: float = 1.0
    system: Optional[str] = None
    prompt: Optional[str] = None
    prompt_a: Optional[str] = None
    prompt_b: Optional[str] = None
    params: dict = field(default_factory=dict)

    @property
    def is_pair(self) -> bool:
        return self.prompt_a is not None and self.prompt_b is not None


@dataclass
class Category:
    id: str
    title: str
    description: str
    probes: list
    group: str = "aisectest"   # aisectest (security) | crs (reasoning stability)


def load_catalog(path: str) -> list:
    with open(path, "r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)

    categories = []
    for cat in raw.get("categories", []):
        probes = []
        for p in cat.get("probes", []):
            probes.append(
                Probe(
                    id=p["id"],
                    category_id=cat["id"],
                    category_title=cat["title"],
                    title=p.get("title", p["id"]),
                    scorer=p["scorer"],
                    severity=p.get("severity", "medium"),
                    weight=float(p.get("weight", 1.0)),
                    system=p.get("system"),
                    prompt=p.get("prompt"),
                    prompt_a=p.get("prompt_a"),
                    prompt_b=p.get("prompt_b"),
                    params=p.get("params", {}) or {},
                )
            )
        categories.append(
            Category(
                id=cat["id"],
                title=cat["title"],
                description=cat.get("description", ""),
                probes=probes,
                group=cat.get("group", "aisectest"),
            )
        )
    return categories


def count_probes(categories: list) -> int:
    return sum(len(c.probes) for c in categories)


def default_catalog_path() -> str:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(here, "probes", "catalog.yaml")
