"""Расчёт без Telegram: python -m metalbot.cli job.json  (JSON с уже подтверждёнными данными)."""
import json
import sys

from .model import job_from_dict
from .report import build_report

if __name__ == "__main__":
    print(build_report(job_from_dict(json.load(open(sys.argv[1], encoding="utf-8")))))
