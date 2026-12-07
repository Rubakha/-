"""Пробное интервью в консоли: python -m metalbot.interview.cli [выход.xlsx]"""
import sys

from ..profile import write_profile_xlsx
from .engine import Interview

if __name__ == "__main__":
    iv = Interview()
    while not iv.finished:
        print("\n" + iv.next_question())
        err = iv.answer(input("> "))
        if err:
            print("!", err)
    for w in iv.warnings:
        print("Проверьте:", w)
    if iv.unknowns:
        print("Не знаю:", ", ".join(iv.unknowns))
    out = sys.argv[1] if len(sys.argv) > 1 else "profile_from_interview.xlsx"
    write_profile_xlsx(iv.profile(), out)
    print("Профиль сохранён:", out)
