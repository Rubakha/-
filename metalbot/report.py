"""Итоговый отчёт: материал, инструмент, часы, техпроцесс. Числа считает код."""
from .materials import BLANK_TYPES, MATERIAL_NAMES, calc_blank
from .model import DEFAULT_RESERVE_PCT, Job
from .norms import calc_operation, is_placeholder, load_norms
from .profile import find_machine, find_price, merged_norms


def build_report(job: Job, norms: dict | None = None, profile: dict | None = None) -> str:
    if profile and norms is None:
        norms = merged_norms(profile)
    norms = norms or load_norms()
    miss = job.missing_fields()
    if miss:
        raise ValueError("не хватает данных: " + ", ".join(miss))
    gen = (profile or {}).get('general', {})
    default_reserve = gen.get('reserve_pct', DEFAULT_RESERVE_PCT)
    reserve = job.reserve_pct if job.reserve_pct is not None else default_reserve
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
        L.append(f"- Запас {default_reserve:g}% это значение по умолчанию, замените своим.")
    L.append("- Плотность справочная; для точного заказа берите данные поставщика.")
    L.append("")
    L.append("2. ИНСТРУМЕНТ (черновик, утверждает технолог)")
    tools = [(o, t) for o in job.operations for t in o.tools]
    L += [f"- {norms['operations'][o.key]['name']}: {t}" for o, t in tools] or ["- Не указан: добавьте вручную."]
    L.append("")
    L.append("3. ВРЕМЯ")
    total = 0.0
    steps = []
    op_cost = 0.0
    warns = []
    for i, o in enumerate(job.operations, 1):
        t = calc_operation(norms, o.key, o.driver_value, job.qty)
        total += t.total_min
        drv = norms["operations"][o.key]["driver_name"]
        L.append(f"- {i}. {t.name} ({drv}: {o.driver_value:g}): штучное {t.per_piece_min:.1f} мин, "
                 f"подготовка {t.setup_min:g} мин, на партию {t.total_min / 60:.2f} ч.")
        steps.append((i, t.name, o))
        if profile:
            m = find_machine(profile, o.key)
            if not m:
                warns.append(f"для операции «{t.name}» в профиле нет станка, стоимость не посчитана")
            else:
                op_cost += t.total_min / 60 * (m["machine_rate"] + m["worker_rate"])
                L.append(f"   станок: {m['name']}")
                big = max(job.blank_dims.values()) if job.blank_dims else 0
                if m["max_length_mm"] and big > m["max_length_mm"]:
                    warns.append(f"заготовка {big:g} мм длиннее предела станка «{m['name']}» ({m['max_length_mm']:g} мм)")
                th = job.blank_dims.get("thickness_mm") or job.blank_dims.get("wall_mm")
                if m["max_thickness_mm"] and th and th > m["max_thickness_mm"]:
                    warns.append(f"толщина {th:g} мм больше предела станка «{m['name']}» ({m['max_thickness_mm']:g} мм)")
    if not job.operations:
        L.append("- Операции не определены.")
    L.append(f"ИТОГО: {total / 60:.2f} ч на партию ({total / 60 / job.qty:.2f} ч на деталь).")
    if is_placeholder(norms):
        L.append("ВНИМАНИЕ: нормы условные (заглушка), это НЕ нормы вашего завода. Оценка ориентировочная.")
    L.append("")
    if profile:
        L.append("")
        L.append("3а. СТОИМОСТЬ (без НДС)")
        price = find_price(profile, job.material, job.grade)
        mat_cost = None
        if price:
            mat_cost = b.total_kg * price["price"]
            L.append(f"- Металл: {b.total_kg:.1f} кг × {price['price']:g} ₽/кг = {mat_cost:,.0f} ₽ (цена от {price['date'] or 'дата не указана'})".replace(",", " "))
        else:
            L.append("- Металл: цена не задана в профиле, не считаю.")
        L.append(f"- Работа (станок и рабочий по профилю): {op_cost:,.0f} ₽".replace(",", " "))
        ovh = profile['general'].get('overhead_pct')
        if mat_cost is not None:
            sub = mat_cost + op_cost
            full = sub * (1 + (ovh or 0) / 100)
            L.append(f"- Накладные: {ovh:g}%" if ovh is not None else "- Накладные не заданы в профиле: считаю 0%.")
            L.append(f"ИТОГО: {full:,.0f} ₽ на партию ({full / job.qty:,.0f} ₽ за деталь).".replace(",", " "))
        for w in warns:
            L.append("ВНИМАНИЕ: " + w)
        L.append("Загрузка станков и людей пока не учитывается.")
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
