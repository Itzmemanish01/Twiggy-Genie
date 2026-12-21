"""Validate the supplied Twiggy v1 JSON and load the catalogue atomically."""

import argparse
import json
import os
from collections import Counter
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg import sql

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw"
SCHEMA = ROOT / "backend/app/db/migrations/001_catalogue.sql"


def read_rows(path, expected_ids):
    rows = json.loads(path.read_text(encoding="utf-8"))
    if len(rows) != len(expected_ids) or {row["id"] for row in rows} != expected_ids:
        raise ValueError(f"{path.name} has missing, duplicate or unexpected IDs")
    return rows


def catalogue():
    restaurant_ids = {f"R{i:03}" for i in range(1, 121)}
    restaurants = read_rows(RAW / "restaurants.json", restaurant_ids)
    dishes = read_rows(RAW / "dishes.json", {f"D{i:04}" for i in range(1, 3001)})
    counts = Counter(dish["restaurant_id"] for dish in dishes)
    if counts != dict.fromkeys(restaurant_ids, 25):
        raise ValueError("Expected exactly 25 dishes for every restaurant")
    for dish in dishes:
        price = dish.pop("price")
        if type(price) is not int or price <= 0:
            raise ValueError(f"Invalid whole-rupee price for {dish['id']}")
        dish["price_paise"] = price * 100
    return restaurants, dishes


def upsert(cursor, table, columns, rows):
    names = [sql.Identifier(name) for name in columns]
    updates = [
        sql.SQL("{0} = EXCLUDED.{0}").format(name) for name in names[1:]
    ]
    statement = sql.SQL(
        "INSERT INTO {} ({}) VALUES ({}) ON CONFLICT (id) DO UPDATE SET {}"
    ).format(
        sql.Identifier(table),
        sql.SQL(", ").join(names),
        sql.SQL(", ").join(sql.Placeholder(name) for name in columns),
        sql.SQL(", ").join(updates),
    )
    cursor.executemany(statement, rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate files only")
    args = parser.parse_args()
    restaurants, dishes = catalogue()
    print(f"Validated {len(restaurants)} restaurants and {len(dishes)} dishes")
    if args.check:
        intents = read_rows(ROOT / "evals/cases/intents.json", set(range(1, 41)))
        for case in intents:
            if not (case["text"] and case["expect"] and case["profile"]["city"]):
                raise ValueError(f"Incomplete intent {case['id']}")
        print(f"Validated {len(intents)} intent IDs and required case fields")
        return

    load_dotenv(ROOT / "backend/.env")
    url = os.getenv("DATABASE_URL")
    if not url:
        parser.error("Set DATABASE_URL in backend/.env or use --check")
    with psycopg.connect(url) as connection, connection.cursor() as cursor:
        cursor.execute(SCHEMA.read_text(encoding="utf-8"))
        upsert(cursor, "restaurants", (
            "id", "name", "city", "cuisine", "description", "lat", "lng",
            "rating", "open_hours", "is_open", "price_band",
        ), restaurants)
        upsert(cursor, "dishes", (
            "id", "restaurant_id", "name", "veg_type", "jain_friendly",
            "spice_level", "allergens", "price_paise", "prep_minutes", "rating",
        ), dishes)
    print("Committed catalogue to PostgreSQL")


if __name__ == "__main__":
    main()
