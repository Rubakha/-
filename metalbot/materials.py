"""Заготовка: масса и расход материала. Всё считается кодом, не нейросетью.
Плотности приблизительные (справочные), для точного заказа берите данные поставщика."""
import math
from dataclasses import dataclass

DENSITY = {  # кг/м3
    "steel": 7850,       # конструкционная углеродистая сталь
    "stainless": 7900,   # нержавеющая, ориентир (у марок 7700-8000)
    "aluminium": 2700,
    "copper": 8900,
    "brass": 8500,
    "titanium": 4500,
}
MATERIAL_NAMES = {
    "steel": "сталь", "stainless": "нержавеющая сталь", "aluminium": "алюминий",
    "copper": "медь", "brass": "латунь", "titanium": "титан",
}
BLANK_TYPES = {"plate": "лист/плита", "round": "круг", "square": "квадрат", "pipe": "труба"}
# обязательные размеры (мм) по типу заготовки
BLANK_DIMS = {
    "plate": ("length_mm", "width_mm", "thickness_mm"),
    "round": ("diameter_mm", "length_mm"),
    "square": ("side_mm", "length_mm"),
    "pipe": ("diameter_mm", "wall_mm", "length_mm"),
}


@dataclass
class BlankResult:
    volume_m3: float
    mass_kg: float          # одна заготовка
    total_kg: float         # на партию с запасом
    reserve_pct: float


def blank_volume_m3(blank_type: str, dims: dict) -> float:
    if blank_type not in BLANK_DIMS:
        raise ValueError(f"неизвестный тип заготовки: {blank_type}")
    missing = [k for k in BLANK_DIMS[blank_type] if not dims.get(k)]
    if missing:
        raise ValueError("не хватает размеров: " + ", ".join(missing))
    d = {k: float(dims[k]) / 1000 for k in BLANK_DIMS[blank_type]}  # мм -> м
    if any(v <= 0 for v in d.values()):
        raise ValueError("размеры должны быть больше нуля")
    if blank_type == "plate":
        return d["length_mm"] * d["width_mm"] * d["thickness_mm"]
    if blank_type == "round":
        return math.pi / 4 * d["diameter_mm"] ** 2 * d["length_mm"]
    if blank_type == "square":
        return d["side_mm"] ** 2 * d["length_mm"]
    if d["wall_mm"] * 2 >= d["diameter_mm"]:
        raise ValueError("стенка трубы не может быть больше радиуса")
    return math.pi * (d["diameter_mm"] - d["wall_mm"]) * d["wall_mm"] * d["length_mm"]


def calc_blank(material: str, blank_type: str, dims: dict, qty: int, reserve_pct: float = 0.0,
               density: float | None = None) -> BlankResult:
    if qty <= 0:
        raise ValueError("количество должно быть больше нуля")
    if reserve_pct < 0:
        raise ValueError("запас не может быть отрицательным")
    rho = density or DENSITY.get(material)
    if not rho:
        raise ValueError(f"нет плотности для материала: {material}")
    vol = blank_volume_m3(blank_type, dims)
    one = vol * rho
    return BlankResult(vol, one, one * qty * (1 + reserve_pct / 100), reserve_pct)
