"""Бот металлообработки, этап 1. Запуск: python -m pytest tests/test_metalbot.py -q"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from metalbot.extract import extract_job, parse_json
from metalbot.flow import Session, apply_correction
from metalbot.materials import calc_blank
from metalbot.model import job_from_dict
from metalbot.norms import calc_operation, load_norms
from metalbot.report import build_report

SHEET = {"name": "Кронштейн", "material": "steel", "grade": "Ст3", "blank_type": "plate",
         "blank_dims": {"length_mm": 3000, "width_mm": 1500, "thickness_mm": 10}, "qty": 1,
         "operations": [{"key": "cutting", "driver_value": 4, "tools": ["сопло 1,5"], "note": "резка по контуру"},
                        {"key": "bending", "driver_value": 2}, {"key": "bad_key", "driver_value": 1}]}


def test_sheet_mass_matches_known_value():
    r = calc_blank("steel", "plate", SHEET["blank_dims"], 1)
    assert r.mass_kg == pytest.approx(353.25)


def test_round_and_pipe_and_reserve():
    r = calc_blank("steel", "round", {"diameter_mm": 100, "length_mm": 1000}, 2, reserve_pct=10)
    assert r.mass_kg == pytest.approx(61.65, abs=0.01)  # pi/4*0.01*1*7850
    assert r.total_kg == pytest.approx(61.65 * 2 * 1.1, abs=0.05)
    p = calc_blank("steel", "pipe", {"diameter_mm": 57, "wall_mm": 3, "length_mm": 1000}, 1)
    assert p.mass_kg == pytest.approx(3.14159 * 0.054 * 0.003 * 7850, abs=0.01)


@pytest.mark.parametrize("args", [
    ("steel", "plate", {"length_mm": 100}, 1), ("steel", "plate", SHEET["blank_dims"], 0),
    ("gold", "plate", SHEET["blank_dims"], 1), ("steel", "pipe", {"diameter_mm": 10, "wall_mm": 6, "length_mm": 5}, 1),
    ("steel", "cube", {}, 1)])
def test_blank_errors(args):
    with pytest.raises(ValueError):
        calc_blank(*args)


def test_operation_time():
    t = calc_operation(load_norms(), "bending", 2, 10)
    assert t.per_piece_min == 2.0 and t.total_min == 2.0 * 10 + 20
    with pytest.raises(ValueError):
        calc_operation(load_norms(), "nope", 1, 1)


def test_job_validation_drops_garbage():
    j = job_from_dict({"material": "unobtainium", "blank_type": "plate", "blank_dims": {"length_mm": "abc"},
                       "qty": "-5", "operations": [{"key": "cutting", "driver_value": "x"}, "junk"]})
    assert j.material == "" and j.qty == 0 and not j.blank_dims
    assert [o.key for o in j.operations] == ["cutting"] and j.operations[0].driver_value == 1.0
    assert set(j.missing_fields()) >= {"material", "qty", "length_mm"}


def test_flow_asks_then_reports():
    d = dict(SHEET); d.pop("qty"); d.pop("grade")
    s = Session(job_from_dict(d))
    assert "Сколько" in s.next_question()
    assert s.answer("abc") and s.answer("0")
    assert s.answer("5") is None
    assert "Марка" in s.next_question(); assert s.answer("Ст3") is None
    assert "Запас" in s.next_question(); assert s.answer("150")
    assert s.answer("12") is None
    s.next_question(); s.answer("нет"); s.next_question(); s.answer("не важен")
    assert s.next_question() is None
    text = build_report(s.job)
    assert "353,25" not in text and "353.25" in text and "заглушка" in text
    assert "ИТОГО" in text and "bad_key" not in text


def test_report_refuses_incomplete():
    with pytest.raises(ValueError):
        build_report(job_from_dict({"material": "steel"}))


def test_corrections():
    s = Session(job_from_dict(SHEET))
    s.next_question()
    assert apply_correction(s, "количество: 20") is None and s.job.qty == 20
    assert apply_correction(s, "толщина: 12") is None and s.job.blank_dims["thickness_mm"] == 12
    assert apply_correction(s, "толщина: -1")
    assert apply_correction(s, "привет") == "not_correction"
    assert apply_correction(s, "материал: золото") not in (None, "not_correction")


def test_parse_json_with_noise():
    assert parse_json('Вот:\n```json\n{"a": 1}\n```')["a"] == 1
    with pytest.raises(ValueError):
        parse_json("нет json")


def test_extract_with_fake_client(tmp_path):
    from reportlab.pdfgen import canvas
    f = tmp_path / "d.pdf"
    c = canvas.Canvas(str(f)); c.drawString(100, 750, "Kronshtejn St3 10mm"); c.save()

    class R:  # поддельный ответ модели
        content = [type("B", (), {"text": json.dumps(SHEET)})()]

    class C:
        class messages:
            @staticmethod
            def create(**kw):
                assert kw["messages"][0]["content"][0]["type"] == "image"
                return R()
    j = extract_job(f.read_bytes(), client=C())
    assert j.material == "steel" and j.qty == 1 and len(j.operations) == 2


def test_db_menu_text_shows_placeholder_warning():
    from metalbot.bot import BTN_DB, BTN_NEW, db_text
    t = db_text()
    assert "заглушка" in t and "Резка" in t and BTN_NEW and BTN_DB


def _filled_profile(tmp_path):
    from openpyxl import load_workbook
    from metalbot.profile import template_bytes
    f = tmp_path / "p.xlsx"
    f.write_bytes(template_bytes())
    wb = load_workbook(f)
    for r in wb["Нормы"].iter_rows(min_row=2, max_row=9):
        r[3].value, r[4].value, r[2].value = 3.0, 10, "Участок 1"
    wb["Станки"].append(["Участок 1", "Лазер", "cutting,drilling", 3000, 500, 3000, 12])
    wb["Станки"].append(["Участок 2", "Листогиб", "bending", 1500, 500, 2500, 6])
    wb["Металл"]["C2"].value = 100
    for r in wb["Общее"].iter_rows(min_row=2):
        if r[0].value == "накладные %":
            r[1].value = 20
    wb.save(f)
    return str(f)


def test_profile_costs_and_warnings(tmp_path):
    from metalbot.profile import load_profile
    prof = load_profile(_filled_profile(tmp_path))
    assert len(prof["machines"]) == 2 and prof["general"]["overhead_pct"] == 20
    job = job_from_dict(SHEET)
    job.reserve_pct = 0
    text = build_report(job, profile=prof)
    assert "35325₽" in text.replace(" ", "")       # 353,25 кг × 100 ₽/кг
    assert "станок: Лазер" in text
    assert "длиннее предела станка «Листогиб»" in text   # 3000 > 2500
    assert "толщина 10 мм больше предела станка «Листогиб»" in text   # 10 > 6
    assert "заглушка" not in text.lower()


def test_profile_rejects_bad_rows(tmp_path):
    from openpyxl import load_workbook
    from metalbot.profile import load_profile
    f = _filled_profile(tmp_path)
    wb = load_workbook(f); wb["Станки"].append(["У", "Станок", "нет_такой", 1, 1, None, None]); wb.save(f)
    with pytest.raises(ValueError):
        load_profile(f)


def _run_interview(answers):
    from metalbot.interview.engine import Interview
    iv = Interview()
    errs = []
    for a in answers:
        assert iv.next_question(), "вопросы кончились раньше ответов"
        e = iv.answer(a)
        if e:
            errs.append(e)
    return iv, errs


FULL = ["ООО Пример",
        "Лазер", "Заготовительный", "1", "3000", "500", "3000", "12", "да",
        "Листогиб", "Гибочный", "5", "1500", "не знаю", "2500", "не знаю", "нет",
        "2,5", "15",         # норма и подготовка резки
        "1,0", "не знаю",    # гибка
        "steel", "Ст3", "95", "нет", "20", "10"]


def test_interview_builds_profile_roundtrip(tmp_path):
    from metalbot.interview.engine import Interview  # noqa: F401
    from metalbot.profile import load_profile, write_profile_xlsx
    iv, errs = _run_interview(FULL)
    assert iv.finished and not errs
    p = iv.profile()
    assert [m["name"] for m in p["machines"]] == ["Лазер", "Листогиб"]
    assert p["machines"][1]["worker_rate"] == 0.0 and p["machines"][1]["max_thickness_mm"] is None
    assert p["norms"]["cutting"] == {"min_per_unit": 2.5, "setup_min": 15.0, "section": "Заготовительный"}
    assert "setup:bending" in "".join(iv.unknowns)
    f = tmp_path / "out.xlsx"
    write_profile_xlsx(p, str(f))
    back = load_profile(str(f))
    assert back["machines"][0]["ops"] == ["cutting"] and back["norms"]["bending"]["min_per_unit"] == 1.0
    assert back["prices"][("steel", "Ст3")]["price"] == 95 and back["general"] == {"overhead_pct": 20.0, "reserve_pct": 10.0}


def test_interview_validation_and_warnings():
    iv, errs = _run_interview(["Завод", "Станок", "Уч", "99", "1", "0", "5", "не знаю", "не знаю", "не знаю", "нет", "1", "1",
                               "steel", "-", "95000", "нет", "не знаю", "не знаю"])
    assert len(errs) == 2 and "Номера" in errs[0] and "Больше нуля" in errs[1]
    assert any("необычно" in w for w in iv.warnings) and any("за тонну" in w for w in iv.warnings)
    assert iv.finished
