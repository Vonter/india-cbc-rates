#!/usr/bin/env python3
"""Parse cached CBC sources into unified and medium-specific rate datasets."""

import json
import logging
import math
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import polars as pl
from bs4 import BeautifulSoup

RAW = Path("raw")
DATA = Path("data")
MEDIA_ORDER = {
    "newspaper": 0,
    "television": 1,
    "fm_radio": 2,
    "community_radio": 3,
    "digital_cinema": 4,
    "internet_website": 5,
    "bulk_sms": 6,
    "outdoor": 7,
}
SCHEMA = {
    "medium": pl.String,
    "provider_name": pl.String,
    "provider_code": pl.String,
    "state": pl.String,
    "city": pl.String,
    "location": pl.String,
    "category": pl.String,
    "language": pl.String,
    "rate_band": pl.String,
    "rate_inr": pl.Float64,
    "rate_unit": pl.String,
    "quantity_from": pl.Int64,
    "quantity_to": pl.Int64,
    "inventory_count": pl.Int64,
    "length": pl.Float64,
    "width": pl.Float64,
    "area": pl.Float64,
    "rental_type": pl.String,
    "valid_until": pl.String,
    "agreement_valid_until": pl.String,
    "status": pl.String,
    "circulation": pl.Int64,
    "periodicity": pl.String,
    "contact": pl.String,
    "marking_scheme": pl.String,
    "website_url": pl.String,
    "website_side": pl.String,
    "serial_number": pl.String,
}
MEDIUM_COLUMNS = {
    "newspaper": (
        "medium",
        "provider_name",
        "provider_code",
        "state",
        "city",
        "category",
        "language",
        "rate_inr",
        "status",
        "circulation",
        "periodicity",
        "contact",
        "marking_scheme",
    ),
    "television": (
        "medium",
        "provider_name",
        "provider_code",
        "category",
        "rate_band",
        "rate_inr",
        "rate_unit",
        "valid_until",
        "status",
    ),
    "fm_radio": (
        "medium",
        "provider_name",
        "provider_code",
        "state",
        "rate_band",
        "rate_inr",
        "rate_unit",
        "status",
    ),
    "community_radio": (
        "medium",
        "provider_name",
        "provider_code",
        "state",
        "city",
        "rate_inr",
        "rate_unit",
    ),
    "digital_cinema": (
        "medium",
        "provider_name",
        "category",
        "rate_inr",
        "rate_unit",
        "inventory_count",
    ),
    "internet_website": (
        "medium",
        "provider_name",
        "provider_code",
        "category",
        "rate_inr",
        "website_url",
        "website_side",
    ),
    "bulk_sms": (
        "medium",
        "provider_name",
        "provider_code",
        "rate_inr",
        "quantity_from",
        "quantity_to",
    ),
    "outdoor": (
        "medium",
        "provider_name",
        "state",
        "city",
        "location",
        "category",
        "rate_inr",
        "length",
        "width",
        "area",
        "rental_type",
        "valid_until",
        "agreement_valid_until",
        "serial_number",
    ),
}
logger = logging.getLogger(__name__)


def clean(value: Any) -> str | None:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    if re.sub(r"[^a-z]", "", text.lower()) in {"none", "null", "nan"}:
        return None
    return text or None


def number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
        return round(result, 6) if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def integer(value: Any) -> int | None:
    value = number(value)
    return int(value) if value is not None and value.is_integer() else None


def iso_date(value: Any) -> str | None:
    text = clean(value)
    if not text:
        return None
    if re.fullmatch(r"\d{12,14}", text):
        return datetime.fromtimestamp(
            int(text) / 1000, tz=timezone.utc
        ).date().isoformat()
    for pattern in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(text[:19], pattern).date().isoformat()
        except ValueError:
            pass
    match = re.search(r"/Date\((\d+)", text)
    if match:
        return datetime.fromtimestamp(
            int(match.group(1)) / 1000, tz=timezone.utc
        ).date().isoformat()
    return text


def record(**values: Any) -> dict[str, Any]:
    return {column: values.get(column) for column in SCHEMA}


def split_provider(value: Any) -> tuple[str | None, str | None]:
    text = clean(value)
    if not text:
        return None, None
    match = re.match(r"^\d+-([A-Z]{2}\d+)-(.+)$", text, re.IGNORECASE)
    if match:
        return clean(match.group(2)), match.group(1).upper()
    match = re.match(r"^(.*?)\s*-\s*((?:TC|FM)\d+)$", text, re.IGNORECASE)
    if match:
        return clean(match.group(1)), match.group(2).upper()
    return text, None


def parse_newspapers() -> list[dict[str, Any]]:
    rows = []
    files = sorted((RAW / "newspapers").glob("*.html"))
    if not files:
        raise FileNotFoundError("No newspaper HTML files; run fetch.py first")

    for path in files:
        soup = BeautifulSoup(path.read_bytes(), "html.parser")
        table = next(
            (
                item
                for item in soup.find_all("table")
                if "Newspaper Code-Name" in item.get_text(" ", strip=True)
            ),
            None,
        )
        if table is None:
            raise ValueError(f"No newspaper table in {path}")
        state_node = soup.find(
            string=lambda text: bool(
                text and re.fullmatch(r"\s*State\s*:\s*[A-Z &]+\s*", text)
            )
        )
        state = (
            clean(re.sub(r"^\s*State\s*:\s*", "", state_node))
            if state_node
            else path.stem.replace("-", " ").upper()
        )

        for tr in table.find_all("tr"):
            cells = [clean(td.get_text(" ", strip=True)) for td in tr.find_all("td")]
            if len(cells) != 11 or not cells[0] or not cells[0].isdigit():
                continue
            name, code = split_provider(cells[3])
            if code is None:
                code_match = re.match(r"^(.*?)\s*-\s*(\d+)$", cells[3] or "")
                if code_match:
                    name, code = clean(code_match.group(1)), code_match.group(2)
            rows.append(
                record(
                    medium="newspaper",
                    provider_name=name,
                    provider_code=code,
                    state=state,
                    city=cells[1],
                    category=cells[2],
                    language=cells[5],
                    rate_inr=number(cells[7]),
                    status=cells[8],
                    circulation=integer(cells[6]),
                    periodicity=cells[4],
                    contact=cells[9],
                    marking_scheme=cells[10],
                )
            )
    logger.info("Parsed %s newspaper listings", len(rows))
    return rows


def semantic_name(name: str) -> str:
    match = re.match(r"^(?:Sum|Min|Max|Count|CountNonNull)\((.*)\)$", name)
    if match:
        name = match.group(1)
    return name.split(".", 1)[-1]


def encoded_rows(dataset: dict) -> list[dict]:
    if dataset.get("DM0"):
        return dataset["DM0"]
    return [
        row
        for partition in dataset.get("PH", [])
        for row in partition.get("DM0", [])
    ]


def decode_powerbi(payload: dict) -> list[dict[str, Any]]:
    data = payload["results"][0]["result"]["data"]
    descriptors = data["descriptor"]["Select"]
    names = {item["Value"]: semantic_name(item["Name"]) for item in descriptors}
    output = []

    for dataset in data["dsr"]["DS"]:
        dictionaries = dataset.get("ValueDicts", {})
        schema: list[dict] = []
        previous: list[Any] = []
        for encoded in encoded_rows(dataset):
            if "S" in encoded:
                schema = encoded["S"]
                if len(previous) != len(schema):
                    previous = [None] * len(schema)
            if not schema:
                raise ValueError("Power BI row schema is missing")
            values = iter(encoded.get("C", []))
            repeat_mask = encoded.get("R", 0)
            null_mask = encoded.get("D", 0)
            current = []
            for index, field in enumerate(schema):
                if repeat_mask & (1 << index):
                    value = previous[index]
                elif null_mask & (1 << index):
                    value = None
                else:
                    value = next(values, None)
                dictionary = field.get("DN")
                if dictionary and isinstance(value, int):
                    values_dict = dictionaries.get(dictionary, [])
                    value = values_dict[value] if value < len(values_dict) else value
                current.append(value)
            previous = current
            output.append(
                {names.get(field["N"], field["N"]): value for field, value in zip(schema, current)}
            )
    return output


def add_rate_rows(
    output: list[dict[str, Any]],
    base: dict[str, Any],
    source: dict[str, Any],
    bands: list[tuple[str, str]],
    unit: str | None,
) -> None:
    added = False
    for field, label in bands:
        rate = number(source.get(field))
        if rate is not None and rate > 0:
            output.append(record(**base, rate_band=label, rate_inr=rate, rate_unit=unit))
            added = True
    if not added:
        output.append(record(**base, rate_unit=unit))


def parse_television(rows: list[dict]) -> list[dict]:
    output = []
    bands = [
        ("6AM-12NOON", "6 am–12 noon"),
        ("7AM-9AM", "7 am–9 am"),
        ("7AM-10AM", "7 am–10 am"),
        ("9AM-12NOON", "9 am–12 noon"),
        ("10AM-7PM", "10 am–7 pm"),
        ("12NOON-5PM", "12 noon–5 pm"),
        ("12NOON-7PM", "12 noon–7 pm"),
        ("5PM-11PM", "5 pm–11 pm"),
        ("7PM-8PM", "7 pm–8 pm"),
        ("7PM-11PM", "7 pm–11 pm"),
        ("8PM-10PM", "8 pm–10 pm"),
        ("10PM-11PM", "10 pm–11 pm"),
    ]
    for row in rows:
        name, code = split_provider(row.get("Column"))
        base = {
            "medium": "television",
            "provider_name": name,
            "provider_code": code,
            "category": clean(row.get("genre")),
            "valid_until": iso_date(row.get("Contract End Date")),
            "status": clean(row.get("Empanelled")),
        }
        add_rate_rows(output, base, row, bands, "per_10_seconds")
    return output


def parse_fm(rows: list[dict]) -> list[dict]:
    output = []
    bands = [
        ("7AM-11AM", "7 am–11 am"),
        ("11AM-6PM", "11 am–6 pm"),
        ("6PM-11PM", "6 pm–11 pm"),
    ]
    for row in rows:
        name, code = split_provider(row.get("Column"))
        base = {
            "medium": "fm_radio",
            "provider_name": name,
            "provider_code": code,
            "state": clean(row.get("st_name")),
            "status": clean(row.get("Status")),
        }
        add_rate_rows(output, base, row, bands, "per_10_seconds")
    return output


def parse_community_radio(rows: list[dict]) -> list[dict]:
    return [
        record(
            medium="community_radio",
            provider_name=clean(row.get("agency_name")),
            provider_code=clean(row.get("AGENCY_CODE")),
            state=clean(row.get("st_name")),
            city=clean(row.get("city")),
            rate_inr=number(row.get("rate")),
            rate_unit="per_10_seconds",
        )
        for row in rows
    ]


def parse_cinema(rows: list[dict]) -> list[dict]:
    output = []
    pairs = [
        ("Rate/10 Sec.(<500)", "Total Theatres Having Seating<500", "seating_lt_500"),
        ("Rate/10 Sec.(>=500)", "Total Theatres Having Seating>=500", "seating_ge_500"),
    ]
    for row in rows:
        for rate_field, count_field, category in pairs:
            rate = number(row.get(rate_field))
            count = integer(row.get(count_field))
            if rate is None and count is None:
                continue
            output.append(
                record(
                    medium="digital_cinema",
                    provider_name=clean(row.get("Group Name")),
                    category=category,
                    rate_inr=rate,
                    rate_unit="per_10_seconds",
                    inventory_count=count,
                )
            )
    return output


def parse_websites(rows: list[dict]) -> list[dict]:
    return [
        record(
            medium="internet_website",
            provider_name=clean(row.get("Website URL")),
            provider_code=clean(row.get("Website Code")),
            category=clean(row.get("IN GRP")),
            rate_inr=number(row.get("Rate")),
            website_url=clean(row.get("Website URL")),
            website_side=clean(row.get("Side")),
        )
        for row in rows
    ]


def parse_sms(rows: list[dict]) -> list[dict]:
    return [
        record(
            medium="bulk_sms",
            provider_name=clean(row.get("agency_name")),
            provider_code=clean(row.get("agency_code")),
            rate_inr=number(row.get("Rate")),
            quantity_from=integer(row.get("SMS_From")),
            quantity_to=integer(row.get("SMS_To")),
        )
        for row in rows
    ]


def parse_outdoor(rows: list[dict]) -> list[dict]:
    return [
        record(
            medium="outdoor",
            provider_name=clean(row.get("Location Name")),
            state=clean(row.get("State Name")),
            city=clean(row.get("City")),
            location=clean(row.get("Location Name")),
            category=clean(row.get("Media Name")),
            rate_inr=number(row.get("Rental")),
            length=number(row.get("Length")),
            width=number(row.get("Width")),
            area=number(row.get("Total Area")),
            rental_type=clean(row.get("Rental_Type")),
            valid_until=iso_date(row.get("CBC Contract Valid Upto")),
            agreement_valid_until=iso_date(row.get("Agreement with Sole Rights Validity")),
            serial_number=clean(row.get("Serial Number_1")),
        )
        for row in rows
    ]


PARSERS = {
    "television": parse_television,
    "fm_radio": parse_fm,
    "community_radio": parse_community_radio,
    "digital_cinema": parse_cinema,
    "internet_website": parse_websites,
    "bulk_sms": parse_sms,
    "outdoor": parse_outdoor,
}


def parse_powerbi() -> list[dict[str, Any]]:
    output = []
    for medium, parser in PARSERS.items():
        path = RAW / "powerbi" / medium / "query.json"
        if not path.exists():
            raise FileNotFoundError(f"Missing {path}; run fetch.py first")
        payload = json.loads(path.read_text())
        decoded = decode_powerbi(payload)
        parsed = parser(decoded)
        if not parsed:
            raise ValueError(f"No {medium} rows parsed")
        output.extend(parsed)
        logger.info("Parsed %s %s rate rows", len(parsed), medium)
    return output


def write_dataset(frame: pl.DataFrame, stem: str) -> None:
    frame.write_parquet(
        DATA / f"{stem}.parquet", compression="zstd", statistics=True
    )
    with zipfile.ZipFile(
        DATA / f"{stem}.csv.zip", "w", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        archive.writestr(f"{stem}.csv", frame.write_csv())
    logger.info("Wrote %s rows and %s columns to %s", frame.height, frame.width, stem)


def main() -> int:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    rows = parse_newspapers() + parse_powerbi()
    frame = pl.DataFrame(rows, schema=SCHEMA, strict=False)
    frame = (
        frame.unique(maintain_order=True)
        .with_columns(
            pl.col("medium").replace_strict(MEDIA_ORDER).alias("_medium_order")
        )
        .sort(
            [
                "_medium_order",
                "state",
                "city",
                "provider_name",
                "provider_code",
                "category",
                "rate_band",
                "quantity_from",
            ],
            nulls_last=True,
        )
        .drop("_medium_order")
    )

    DATA.mkdir(exist_ok=True)
    write_dataset(frame, "cbc-rates")
    for medium, columns in MEDIUM_COLUMNS.items():
        medium_frame = frame.filter(pl.col("medium") == medium).select(columns)
        write_dataset(medium_frame, f"cbc-rates-{medium.replace('_', '-')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
