"""Профиль завода: нормы по участкам, станки, цены металла, накладные. Хранится в Excel, который заполняет владелец.
Листы: «Нормы», «Станки», «Металл», «Общее». Пустые или неверные строки отклоняются с понятной ошибкой."""
import copy
import os
from datetime import date

from .materials import DENSITY
from .norms import load_norms

SHEETS = {
    "Нормы": ["Код операции", "Операция", "Участок", "Мин на единицу", "Подготовка, мин"],
    "Станки": ["Участок", "Станок", "Коды операций (через запятую)", "Стоимость станко-часа, ₽",
               "Оплата рабочего, ₽/ч", "Макс. длина заготовки, мм", "Макс. толщина, мм"],
    "Металл": ["Материал (код)", "Марка", "Цена, ₽/кг", "Дата цены"],
    "Общее": ["Параметр", "Значение"],
}
GENERAL_KEYS = {"накладные %": "overhead_pct", "запас на отход %": "reserve_pct"}


def template_bytes() -> bytes:
    import io

    from openpyxl import Workbook
    wb = Workbook()
    wb.remove(wb.active)
    ops = load_norms()["operations"]
    for title, head in SHEETS.items():
        ws = wb.create_sheet(title)
        ws.append(head)
        if title == "Нормы":
            for k, n in ops.items():
                ws.append([k, n["name"], "", None, None])
        elif title == "Металл":
            ws.append(["steel", "Ст3", None, date.today().isoformat()])
        elif title == "Общее":
            for k in GENERAL_KEYS:
                ws.append([k, None])
        elif title == "Станки":
            ws.append(["", "", "", None, None, None, None])
    ws = wb["Нормы"]
    ws.cell(row=len(ops) + 3, column=1, value="Коды операций менять нельзя. Допустимые материалы: " + ", ".join(DENSITY))
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _num(v, name, row, allow_none=False):
    if v in (None, ""):
        if allow_none:
            return None
        raise ValueError(f"{name}, строка {row}: пусто")
    try:
        x = float(str(v).replace(",", ".").replace(" ", ""))
    except ValueError:
        raise ValueError(f"{name}, строка {row}: не число ({v})") from None
    if x < 0:
        raise ValueError(f"{name}, строка {row}: отрицательное значение")
    return x


def load_profile(path: str) -> dict:
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True)
    for s in SHEETS:
        if s not in wb.sheetnames:
            raise ValueError(f"нет листа «{s}»")
    base = load_norms()["operations"]
    prof = {"norms": {}, "machines": [], "prices": {}, "general": {}}
    for i, r in enumerate(wb["Нормы"].iter_rows(min_row=2, values_only=True), 2):
        key = str(r[0] or "").strip()
        if key not in base:
            continue  # пояснения и пустые строки
        if r[3] in (None, ""):
            continue  # норма не заполнена, остаётся без неё
        prof["norms"][key] = {"section": str(r[2] or ""), "min_per_unit": _num(r[3], "Нормы", i),
                              "setup_min": _num(r[4], "Нормы", i, True) or 0.0}
    for i, r in enumerate(wb["Станки"].iter_rows(min_row=2, values_only=True), 2):
        if not (r[1] and str(r[1]).strip()):
            continue
        codes = [c.strip() for c in str(r[2] or "").split(",") if c.strip()]
        bad = [c for c in codes if c not in base]
        if bad or not codes:
            raise ValueError(f"Станки, строка {i}: неверные коды операций {bad or '(пусто)'}")
        prof["machines"].append({"section": str(r[0] or ""), "name": str(r[1]).strip(), "ops": codes,
                                 "machine_rate": _num(r[3], "Станки", i), "worker_rate": _num(r[4], "Станки", i, True) or 0.0,
                                 "max_length_mm": _num(r[5], "Станки", i, True), "max_thickness_mm": _num(r[6], "Станки", i, True)})
    for i, r in enumerate(wb["Металл"].iter_rows(min_row=2, values_only=True), 2):
        mat = str(r[0] or "").strip()
        if not mat or r[2] in (None, ""):
            continue
        if mat not in DENSITY:
            raise ValueError(f"Металл, строка {i}: неизвестный материал «{mat}»")
        prof["prices"][(mat, str(r[1] or "").strip())] = {"price": _num(r[2], "Металл", i), "date": str(r[3] or "")[:10]}
    for r in wb["Общее"].iter_rows(min_row=2, values_only=True):
        k = GENERAL_KEYS.get(str(r[0] or "").strip().lower())
        if k and r[1] not in (None, ""):
            prof["general"][k] = _num(r[1], "Общее", 0)
    return prof


def merged_norms(prof: dict) -> dict:
    """Нормы завода поверх справочника (названия и параметры остаются из справочника)."""
    n = copy.deepcopy(load_norms())
    n["_note"] = "Нормы вашего завода из загруженного профиля."
    for k, v in prof["norms"].items():
        n["operations"][k]["min_per_unit"] = v["min_per_unit"]
        n["operations"][k]["setup_min"] = v["setup_min"]
    missing = [k for k in n["operations"] if k not in prof["norms"]]
    if missing:
        n["_note"] = "ЗАГЛУШКА для операций без вашей нормы: " + ", ".join(missing)
    return n


def find_machine(prof: dict, op_key: str):
    return next((m for m in prof["machines"] if op_key in m["ops"]), None)


def find_price(prof: dict, material: str, grade: str):
    return prof["prices"].get((material, grade)) or prof["prices"].get((material, ""))


def profile_path() -> str:
    return os.path.join(os.getenv("DATA_DIR", "."), "metalbot_profile.xlsx")


def current_profile():
    p = profile_path()
    return load_profile(p) if os.path.exists(p) else None


def write_profile_xlsx(prof: dict, path: str) -> None:
    """Записывает профиль в тот же Excel-формат, что читает load_profile."""
    from openpyxl import Workbook
    wb = Workbook()
    wb.remove(wb.active)
    ops = load_norms()["operations"]
    ws = wb.create_sheet("Нормы"); ws.append(SHEETS["Нормы"])
    for k, n in ops.items():
        v = prof["norms"].get(k)
        ws.append([k, n["name"], v["section"] if v else "", v["min_per_unit"] if v else None, v["setup_min"] if v else None])
    ws = wb.create_sheet("Станки"); ws.append(SHEETS["Станки"])
    for m in prof["machines"]:
        ws.append([m["section"], m["name"], ",".join(m["ops"]), m["machine_rate"], m["worker_rate"],
                   m["max_length_mm"], m["max_thickness_mm"]])
    ws = wb.create_sheet("Металл"); ws.append(SHEETS["Металл"])
    for (mat, grade), v in prof["prices"].items():
        ws.append([mat, grade, v["price"], v["date"]])
    ws = wb.create_sheet("Общее"); ws.append(SHEETS["Общее"])
    for name, key in GENERAL_KEYS.items():
        ws.append([name, prof["general"].get(key)])
    wb.save(path)
