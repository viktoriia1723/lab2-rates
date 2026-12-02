#!/usr/bin/env python3
"""ЛР №2: курс гривні (USD, EUR) за 2022 рік з API НБУ -> JSON -> CSV -> S3.

Запуск на інстансі:
    python3 get_rates.py

Перед запуском вкажіть ім'я свого бакета в BUCKET (або змінній середовища BUCKET).
"""
import csv
import json
import os
import time
import urllib.request
from datetime import datetime

import boto3

BUCKET = os.environ.get("BUCKET", "ІМЯ_ВАШОГО_БАКЕТА")  # <-- змініть
CURRENCIES = ["usd", "eur"]
START, END = "20220101", "20221231"
API = (
    "https://bank.gov.ua/NBU_Exchange/exchange_site"
    "?start={start}&end={end}&valcode={code}&sort=exchangedate&order=asc&json"
)


def fetch_json(code, retries=3):
    """Завантажує курс однієї валюти за період. Повертає список словників."""
    url = API.format(start=START, end=END, code=code)
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(url, timeout=60) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # мережева помилка, таймаут тощо
            print(f"[{code}] спроба {attempt}/{retries} невдала: {exc}")
            time.sleep(3)
    raise RuntimeError(f"Не вдалося отримати дані для {code}")


def save_json(code, data):
    path = f"rates_{code}_2022.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"Збережено {path} ({len(data)} записів)")
    return path


def json_to_csv(all_data, path="rates_2022.csv"):
    """Конвертує JSON у CSV: date,currency,rate."""
    rows = []
    for code, data in all_data.items():
        for item in data:
            # НБУ повертає дату у форматі ДД.ММ.РРРР
            date = datetime.strptime(item["exchangedate"], "%d.%m.%Y").date()
            rows.append((date.isoformat(), item["cc"], item["rate"]))
    rows.sort()
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "currency", "rate"])
        writer.writerows(rows)
    print(f"Збережено {path} ({len(rows)} рядків)")
    return path


def upload(s3, local_path, key):
    s3.upload_file(local_path, BUCKET, key)
    print(f"Вивантажено s3://{BUCKET}/{key}")


def main():
    all_data = {}
    json_files = []
    for code in CURRENCIES:
        data = fetch_json(code)
        all_data[code] = data
        json_files.append(save_json(code, data))

    csv_file = json_to_csv(all_data)

    s3 = boto3.client("s3")
    for p in json_files:
        upload(s3, p, f"data/{p}")
    upload(s3, csv_file, f"data/{csv_file}")


if __name__ == "__main__":
    main()
