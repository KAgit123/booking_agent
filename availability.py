import json
from pathlib import Path

AVAIL_FILE = Path("availability.json")
BOOKINGS_FILE = Path("bookings.json")

# Starting availability (used only if no file exists yet)
availability = {
    "2026-01-20": ["10:00", "11:00", "14:00"],
    "2026-01-21": ["09:00", "13:00"],
    "2026-01-22": ["15:00"]
}

bookings = []  # in‑memory list


def save_bookings():
    """Save all bookings to bookings.json."""
    BOOKINGS_FILE.write_text(json.dumps(bookings, indent=2))


def save_availability():
    """Save availability to availability.json."""
    AVAIL_FILE.write_text(json.dumps(availability, indent=2))

