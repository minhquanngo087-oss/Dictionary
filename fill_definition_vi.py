"""
Fill the definition_vi column in wiktionary.db using Vietnamese Wiktionary data from kaikki.org.

Downloads vi-extract.jsonl.gz (Vietnamese Wiktionary dump), extracts English-language entries,
and updates the definition_vi column in the local SQLite database.
"""

import gzip
import json
import os
import sqlite3
import sys
import urllib.request
from collections import defaultdict

# --- Configuration ---
DATA_DIR = os.path.join(os.path.expanduser("~"), ".local", "share", "dict-data")
DB_PATH = os.path.join(DATA_DIR, "wiktionary.db")
VI_DATA_URL = "https://kaikki.org/dictionary/downloads/vi/vi-extract.jsonl.gz"
VI_DATA_FILE = os.path.join(DATA_DIR, "vi-extract.jsonl.gz")


def download_vi_data():
    """Download Vietnamese Wiktionary data if not already present."""
    if os.path.exists(VI_DATA_FILE):
        size_mb = os.path.getsize(VI_DATA_FILE) / (1024 * 1024)
        print(f"Vietnamese data already downloaded ({size_mb:.1f} MB): {VI_DATA_FILE}")
        return

    os.makedirs(DATA_DIR, exist_ok=True)
    print(f"Downloading Vietnamese Wiktionary data (~29 MB compressed)...")
    print(f"  URL: {VI_DATA_URL}")
    print(f"  Saving to: {VI_DATA_FILE}")

    def report_progress(block_num, block_size, total_size):
        downloaded = block_num * block_size
        if total_size > 0:
            pct = min(100, downloaded * 100 / total_size)
            mb = downloaded / (1024 * 1024)
            total_mb = total_size / (1024 * 1024)
            sys.stdout.write(f"\r  Progress: {mb:.1f}/{total_mb:.1f} MB ({pct:.0f}%)")
            sys.stdout.flush()

    urllib.request.urlretrieve(VI_DATA_URL, VI_DATA_FILE, reporthook=report_progress)
    print("\n  Download complete!")


def extract_definition_from_senses(senses):
    """Extract a clean Vietnamese definition string from the senses list."""
    definitions = []
    for sense in senses:
        glosses = sense.get("glosses", [])
        if glosses:
            # Take the first gloss (the main definition text)
            definitions.append(glosses[0])
    return "\n".join(definitions) if definitions else ""


def parse_vi_data():
    """Parse the Vietnamese Wiktionary JSONL data and extract English-word definitions.

    Returns a dict: {(word_lower, pos_lower): vietnamese_definition_string}
    """
    print(f"\nParsing Vietnamese Wiktionary data...")

    # Map Vietnamese POS names to the English POS names used in the DB
    pos_map = {
        # Vietnamese POS -> Canonical POS used in wiktionary.db
        "noun": "noun",
        "verb": "verb",
        "adj": "adj",
        "adv": "adv",
        "pron": "pron",
        "prep": "prep",
        "conj": "conj",
        "det": "det",
        "num": "num",
        "intj": "intj",
        "particle": "particle",
        "affix": "affix",
        "prefix": "prefix",
        "suffix": "suffix",
        "phrase": "phrase",
        "proverb": "proverb",
        "abbrev": "abbrev",
        "name": "name",
        # Common Vietnamese-language POS labels
        "danh từ": "noun",
        "động từ": "verb",
        "tính từ": "adj",
        "phó từ": "adv",
        "trạng từ": "adv",
        "đại từ": "pron",
        "giới từ": "prep",
        "liên từ": "conj",
        "thán từ": "intj",
        "mạo từ": "det",
        "số từ": "num",
    }

    vi_defs = {}  # (word_lower, pos) -> definition
    total_entries = 0
    english_entries = 0
    matched_entries = 0

    with gzip.open(VI_DATA_FILE, "rt", encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue

            total_entries += 1

            # Only process English-language entries
            lang = entry.get("lang", "")
            lang_code = entry.get("lang_code", "")
            if lang_code != "en" and lang.lower() not in ("english", "tiếng anh"):
                continue

            english_entries += 1

            word = entry.get("word", "").strip()
            if not word:
                continue

            # Get POS
            raw_pos = entry.get("pos", "").strip().lower()
            pos = pos_map.get(raw_pos, raw_pos)

            # Extract definition from senses
            senses = entry.get("senses", [])
            definition = extract_definition_from_senses(senses)
            if not definition:
                continue

            key = (word.lower(), pos)
            # If we already have a definition for this word+pos, append
            if key in vi_defs:
                existing = vi_defs[key]
                # Don't duplicate
                if definition not in existing:
                    vi_defs[key] = existing + "\n" + definition
            else:
                vi_defs[key] = definition
                matched_entries += 1

            if line_num % 50000 == 0:
                print(f"  Processed {line_num:,} lines... ({english_entries:,} English entries found)")

    print(f"\n  Total entries in VI data: {total_entries:,}")
    print(f"  English-language entries: {english_entries:,}")
    print(f"  Unique word+POS with definitions: {matched_entries:,}")

    return vi_defs


def update_database(vi_defs):
    """Update the definition_vi column in the database."""
    print(f"\nUpdating database: {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # First, get all existing words and their POS from the DB
    print("  Loading existing words from database...")
    cursor.execute("SELECT rowid, word, part_of_speech FROM words")
    db_rows = cursor.fetchall()
    print(f"  Found {len(db_rows):,} entries in database")

    # Build a word-only fallback index for fast lookup
    print("  Building word-only fallback index...")
    word_only_defs = {}
    for (w, p), d in vi_defs.items():
        if w not in word_only_defs:
            word_only_defs[w] = d

    # Build update list
    updates = []
    for rowid, word, pos in db_rows:
        word_lower = word.lower() if word else ""
        pos_lower = pos.lower() if pos else ""

        # Try exact word+pos match first
        key = (word_lower, pos_lower)
        vi_def = vi_defs.get(key)

        # Fallback: match by word only (any POS)
        if not vi_def:
            vi_def = word_only_defs.get(word_lower)

        if vi_def:
            updates.append((vi_def, rowid))

    print(f"  Matched {len(updates):,} entries with Vietnamese definitions")

    # Batch update
    if updates:
        print(f"  Writing updates to database...")
        batch_size = 10000
        for i in range(0, len(updates), batch_size):
            batch = updates[i : i + batch_size]
            cursor.executemany(
                "UPDATE words SET definition_vi = ? WHERE rowid = ?", batch
            )
            conn.commit()
            done = min(i + batch_size, len(updates))
            print(f"    Updated {done:,}/{len(updates):,} entries")

    conn.close()
    print(f"\n  Done! Updated {len(updates):,} entries with Vietnamese definitions.")


def main():
    if not os.path.exists(DB_PATH):
        print(f"ERROR: Database not found at {DB_PATH}")
        print("Please run setup_dictionary.py first to create the database.")
        sys.exit(1)

    # Step 1: Download Vietnamese data
    download_vi_data()

    # Step 2: Parse and extract English-word Vietnamese definitions
    vi_defs = parse_vi_data()

    if not vi_defs:
        print("\nERROR: No Vietnamese definitions found for English words.")
        print("The data source may have changed format.")
        sys.exit(1)

    # Step 3: Update the database
    update_database(vi_defs)

    # Step 4: Verify
    print("\n--- Verification ---")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT COUNT(*) FROM words WHERE definition_vi IS NOT NULL AND definition_vi != ''"
    )
    filled = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM words")
    total = cursor.fetchone()[0]
    print(f"  Total entries: {total:,}")
    print(f"  With Vietnamese definition: {filled:,}")
    print(f"  Coverage: {filled * 100 / total:.1f}%")

    print("\n  Sample entries with Vietnamese definitions:")
    cursor.execute(
        "SELECT word, part_of_speech, substr(definition_vi, 1, 100) "
        "FROM words WHERE definition_vi IS NOT NULL AND definition_vi != '' "
        "ORDER BY RANDOM() LIMIT 5"
    )
    for word, pos, vi_def in cursor.fetchall():
        print(f"    {word} ({pos}): {vi_def}")

    conn.close()


if __name__ == "__main__":
    main()
