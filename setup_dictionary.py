#!/usr/bin/env python3
"""
setup_dictionary.py – Build the local Wiktionary SQLite database.

Downloads the English Wiktionary JSONL dump from kaikki.org, parses each
entry for word, part of speech, IPA, and definitions, then stores them in
  ~/.local/share/dict-data/wiktionary.db
which grammar.py queries for offline lookups.

Usage:
    python setup_dictionary.py          # download + build (first time)
    python setup_dictionary.py --rebuild  # re-parse cached download
"""

import gzip
import json
import os
import sqlite3
import sys
import urllib.request
import time

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
DUMP_URL = (
    "https://kaikki.org/dictionary/raw-wiktextract-data.json.gz"
)
CACHE_DIR = os.path.expanduser("~/.local/share/dict-data")
GZ_PATH = os.path.join(CACHE_DIR, "raw-wiktextract-data.json.gz")
DB_PATH = os.path.join(CACHE_DIR, "wiktionary.db")

# Only keep entries whose language code is English
TARGET_LANG = "English"


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------
def download_dump():
    """Download the compressed Wiktionary dump (skip if already cached)."""
    os.makedirs(CACHE_DIR, exist_ok=True)

    if os.path.exists(GZ_PATH):
        size_mb = os.path.getsize(GZ_PATH) / (1024 * 1024)
        print(f"[✓] Cached dump found ({size_mb:.0f} MB): {GZ_PATH}")
        return

    print(f"[↓] Downloading Wiktionary dump …")
    print(f"    URL:  {DUMP_URL}")
    print(f"    Dest: {GZ_PATH}")
    print("    (This is ~400-500 MB — may take a few minutes.)\n")

    start = time.time()

    def _progress(block_num, block_size, total_size):
        done = block_num * block_size
        if total_size > 0:
            pct = min(done / total_size * 100, 100)
            mb = done / (1024 * 1024)
            total_mb = total_size / (1024 * 1024)
            print(f"\r    {mb:.1f} / {total_mb:.0f} MB  ({pct:.0f}%)", end="", flush=True)
        else:
            mb = done / (1024 * 1024)
            print(f"\r    {mb:.1f} MB downloaded", end="", flush=True)

    urllib.request.urlretrieve(DUMP_URL, GZ_PATH, reporthook=_progress)
    elapsed = time.time() - start
    size_mb = os.path.getsize(GZ_PATH) / (1024 * 1024)
    print(f"\n[✓] Download complete: {size_mb:.0f} MB in {elapsed:.0f}s\n")


# ---------------------------------------------------------------------------
# Parse + Build DB
# ---------------------------------------------------------------------------
def build_database():
    """Stream-parse the JSONL dump and insert English entries into SQLite."""
    if not os.path.exists(GZ_PATH):
        print("[✗] Dump file not found. Run download first.")
        sys.exit(1)

    print(f"[⚙] Building database: {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # (Re)create table
    cur.execute("DROP TABLE IF EXISTS words")
    cur.execute("""
        CREATE TABLE words (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            word            TEXT    NOT NULL,
            part_of_speech  TEXT,
            definition      TEXT,
            ipa             TEXT
        )
    """)
    conn.commit()

    inserted = 0
    skipped = 0
    batch = []
    BATCH_SIZE = 5000

    print("    Parsing entries (this may take several minutes) …\n")
    start = time.time()

    with gzip.open(GZ_PATH, "rt", encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                skipped += 1
                continue

            # Filter: English only
            lang = entry.get("lang") or entry.get("lang_code", "")
            if lang != TARGET_LANG and lang != "en":
                continue

            word = entry.get("word", "").strip()
            if not word:
                continue

            pos = entry.get("pos", "").strip()

            # Extract IPA (first pronunciation that has an IPA field)
            ipa = ""
            for sound in entry.get("sounds", []):
                if "ipa" in sound:
                    ipa = sound["ipa"]
                    break

            # Extract definitions from senses
            for sense in entry.get("senses", []):
                glosses = sense.get("glosses", [])
                raw_glosses = sense.get("raw_glosses", glosses)
                for gloss in (raw_glosses or glosses):
                    if gloss and len(gloss.strip()) >= 2:
                        batch.append((word, pos, gloss.strip(), ipa))
                        inserted += 1
                        break  # one definition per sense
                break  # first sense only (keeps DB manageable)

            # Flush batch
            if len(batch) >= BATCH_SIZE:
                cur.executemany(
                    "INSERT INTO words (word, part_of_speech, definition, ipa) VALUES (?, ?, ?, ?)",
                    batch,
                )
                conn.commit()
                batch.clear()

            if line_no % 50_000 == 0:
                print(f"    … processed {line_no:,} lines  |  {inserted:,} entries inserted")

    # Final flush
    if batch:
        cur.executemany(
            "INSERT INTO words (word, part_of_speech, definition, ipa) VALUES (?, ?, ?, ?)",
            batch,
        )
        conn.commit()

    # Create index for fast lookups
    print("\n    Creating index on 'word' column …")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_word ON words (word COLLATE NOCASE)")
    conn.commit()
    conn.close()

    elapsed = time.time() - start
    db_size_mb = os.path.getsize(DB_PATH) / (1024 * 1024)
    print(f"\n[✓] Database built in {elapsed:.0f}s")
    print(f"    Entries: {inserted:,}")
    print(f"    Skipped: {skipped:,}")
    print(f"    DB size: {db_size_mb:.1f} MB")
    print(f"    Path:    {DB_PATH}\n")


# ---------------------------------------------------------------------------
# Quick sanity check
# ---------------------------------------------------------------------------
def verify():
    """Look up a few common words to confirm the DB works."""
    if not os.path.exists(DB_PATH):
        return
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    test_words = ["hello", "run", "beautiful", "quickly"]
    print("[🔍] Quick verification:")
    for w in test_words:
        cur.execute(
            "SELECT part_of_speech, definition FROM words WHERE word = ? LIMIT 1",
            (w,),
        )
        row = cur.fetchone()
        if row:
            print(f"    ✓ {w:12s} → ({row[0]}) {row[1][:60]}")
        else:
            print(f"    ✗ {w:12s} → NOT FOUND")
    conn.close()
    print()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 60)
    print("  Wiktionary Dictionary Setup")
    print("=" * 60)
    print()

    rebuild = "--rebuild" in sys.argv

    if not rebuild:
        download_dump()

    build_database()
    verify()

    print("Done! grammar.py will now use this database for offline lookups.")
