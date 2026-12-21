
import csv
import json
from pathlib import Path

# Locate the project's dataset folder.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = PROJECT_ROOT / "dataset" / "dishes.csv"
OUTPUT_FILE = PROJECT_ROOT / "dataset" / "dishes_cleaned.csv"


def clean_allergens(value: str) -> str:
    """Convert semicolon-separated allergens into a JSON array."""
    value = (value or "").strip()

    # Empty cells become an empty JSON array.
    if not value:
        return "[]"

    # Support cells that are already formatted as JSON arrays.
    if value.startswith("["):
        try:
            allergens = json.loads(value)
            if isinstance(allergens, list):
                return json.dumps(
                    [str(item).strip() for item in allergens if str(item).strip()]
                )
        except json.JSONDecodeError:
            pass

    # Convert semicolon-separated values into a JSON array.
    allergens = [
        item.strip()
        for item in value.split(";")
        if item.strip()
    ]

    return json.dumps(allergens)


def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Could not find: {INPUT_FILE}")

    cleaned_count = 0
    empty_count = 0

    with INPUT_FILE.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)

        if not reader.fieldnames or "allergens" not in reader.fieldnames:
            raise ValueError("The CSV must contain an 'allergens' column.")

        with OUTPUT_FILE.open("w", encoding="utf-8", newline="") as destination:
            writer = csv.DictWriter(
                destination,
                fieldnames=reader.fieldnames,
            )
            writer.writeheader()

            for row in reader:
                original = row.get("allergens", "")
                row["allergens"] = clean_allergens(original)

                if not (original or "").strip():
                    empty_count += 1

                cleaned_count += 1
                writer.writerow(row)

    print("CSV cleaning completed successfully!")
    print(f"Rows processed: {cleaned_count}")
    print(f"Blank allergen cells converted to []: {empty_count}")
    print(f"Cleaned file: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
