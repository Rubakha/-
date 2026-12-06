"""Итоговый отчёт: материал, инструмент, часы, техпроцесс. Числа считает код."""
from .materials import BLANK_TYPES, MATERIAL_NAMES, calc_blank
from .model import DEFAULT_RESERVE_PCT, Job
from .norms import calc_operation, is_placeholder, load_norms


def build_report(job: Job, norms: dict | None = None) -> str:
    norms = norms or load_norms()
    miss = job.missing_fields()
    if miss:
        raise ValueError("не хватает данных: " + ", ".join(miss))
    reserve = job.reserve_pct if job.reserve_pct is not None else DEFAULT_RESERVE_PCT
    b = calc_blank(job.material, job.blank_type, job.blank_dims, job.qty, reserve)
    L = []
    L.append(f"ДЕТАЛЬ: {job.name or 'без названия'}; партия {job.qty} шт.")
    L.append("")
    L.append("1. МАТЕРИАЛ")
    mat = MATERIAL_NAMES[job.material] + (f", марка {job.grade}" if job.grade else "")
    dims = ", ".join(f"{k.replace('_mm', '')} {v:g} мм" for k, v in job.blank_dims.items())
    L.append(f"- {mat}; заготовка: {BLANK_TYPES[job.blank_type]} ({dims}).")
    L.append(f"- Масса одной заготовки {b.mass_kg:.2f} кг. На партию с запасом {reserve:g}%: {b.total_kg:.1f} кг.")
    if job.reserve_pct is None:
        L.append(f"- Запас {DEFAULT_RESERVE_PCT:g}% это допущение бота, замените своим.")
    L.append("- Плотность справочная; для точного заказа берите данные поставщика.")
    L.append("")
    L.append("2. ИНСТРУМЕНТ (черновик, утверждает технолог)")
    tools = [(o, t) for o in job.operations for t in o.tools]
    L += [f"- {norms['operations'][o.key]['name']}: {t}" for o, t in tools] or ["- Не указан: добавьте вручную."]
    L.append("")
    L.append("3. ВРЕМЯ")
    total = 0.0
    steps = []
    for i, o in enumerate(job.operations, 1):
        t = calc_operation(norms, o.key, o.driver_value, job.qty)
        total += t.total_min
        drv = norms["operations"][o.key]["driver_name"]
        L.append(f"- {i}. {t.name} ({drv}: {o.driver_value:g}): штучное {t.per_piece_min:.1f} мин, "
                 f"подготовка {t.setup_min:g} мин, на партию {t.total_min / 60:.2f} ч.")
        steps.append((i, t.name, o))
    if not job.operations:
        L.append("- Операции не определены.")
    L.append(f"ИТОГО: {total / 60:.2f} ч на партию ({total / 60 / job.qty:.2f} ч на деталь).")
    if is_placeholder(norms):
        L.append("ВНИМАНИЕ: нормы условные (заглушка), это НЕ нормы вашего завода. Оценка ориентировочная.")
    L.append("")
    L.append("4. ТЕХПРОЦЕСС (черновик маршрута)")
    L.append("0. Входной контроль материала и чертежа.")
    for i, name, o in steps:
        L.append(f"{i}. {name}" + (f": {o.note}" if o.note else "."))
    L.append(f"{len(steps) + 1}. Контроль размеров по чертежу" + (f", покрытие: {job.coating}" if job.coating else "") + ".")
    if job.deadline:
        L.append(f"Срок по запросу: {job.deadline} (загрузка станков в версии 1 не учитывается).")
    L.append("")
    L.append("Все цифры с чертежа должны быть подтверждены вами. Техпроцесс и режимы утверждает технолог.")
    return "\n".join(L)
