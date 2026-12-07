"""Нормы времени. Этап 1: условная таблица-заглушка. Этап 2: профиль завода из файла."""
import json
import os
from dataclasses import dataclass

DEFAULT_PATH = os.path.join(os.path.dirname(__file__), "data", "norms_default.json")


def load_norms(path: str | None = None) -> dict:
    with open(path or os.getenv("METALBOT_NORMS", DEFAULT_PATH), encoding="utf-8") as f:
        return json.load(f)


@dataclass
class OpTime:
    key: str
    name: str
    per_piece_min: float    # штучное время
    setup_min: float        # подготовительно-заключительное на партию
    total_min: float        # на партию


def calc_operation(norms: dict, key: str, driver_value: float, qty: int) -> OpTime:
    ops = norms["operations"]
    if key not in ops:
        raise ValueError(f"нет нормы для операции: {key}")
    if driver_value < 0 or qty <= 0:
        raise ValueError("значение параметра >= 0, количество > 0")
    n = ops[key]
    per_piece = n["min_per_unit"] * driver_value
    total = per_piece * qty + n["setup_min"]
    return OpTime(key, n["name"], per_piece, n["setup_min"], total)


def is_placeholder(norms: dict) -> bool:
    return "ЗАГЛУШКА" in norms.get("_note", "")
