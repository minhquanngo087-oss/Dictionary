#!/usr/bin/env python3
"""
setup_dictionary.py – Build the local Wiktionary SQLite database.

Downloads the English Wiktionary JSONL dump from kaikki.org, parses each
entry for word, part of speech, IPA, definitions, examples, and stores them in
  ~/.local/share/dict-data/wiktionary.db
which grammar.py queries for offline lookups.

Schema:
  words(id, word, part_of_speech, definition, definition_vi, examples, ipa, is_us_english)

    definition     – Full English definition (all senses, numbered)
    definition_vi  – Vietnamese definition (empty; fill manually or via your own source)
    examples       – Example sentences from Wiktionary (newline-separated)
    ipa            – IPA pronunciation
    is_us_english  – TRUE if entry is marked as US English in Wiktionary

Usage:
    python setup_dictionary.py           # download + build (first time)
    python setup_dictionary.py --rebuild # re-parse cached download
"""

import gzip
import json
import os
import re
import sqlite3
import sys
import urllib.request
import time

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
DUMP_URL = "https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz"
CACHE_DIR = os.path.expanduser("~/.local/share/dict-data")
GZ_PATH   = os.path.join(CACHE_DIR, "raw-wiktextract-data.jsonl.gz")
DB_PATH   = os.path.join(CACHE_DIR, "wiktionary.db")

TARGET_LANG = "English"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _clean_text(text: str) -> str:
    """Remove wiki markup and normalise whitespace."""
    # Strip {{...}} templates
    text = re.sub(r"\{\{[^}]*\}\}", "", text)
    # Strip [[links|label]] → label
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    # Strip remaining HTML-like tags
    text = re.sub(r"<[^>]+>", "", text)
    return " ".join(text.split()).strip()


def _build_definition(senses: list) -> str:
    """
    Combine all senses into a clear, numbered English definition string.

    Each sense becomes one numbered entry.  If a sense has qualified/tagged
    glosses (e.g. 'archaic', 'figurative') those tags are prepended so the
    reader has full context.
    """
    parts = []
    num = 1
    for sense in senses:
        raw_glosses = sense.get("raw_glosses") or sense.get("glosses", [])
        if not raw_glosses:
            continue

        # The last raw_gloss is usually the cleanest full definition
        gloss = _clean_text(raw_glosses[-1])
        if not gloss or len(gloss) < 3:
            continue

        # Tags like "archaic", "informal", "figurative" → prepend in brackets
        tags = sense.get("tags", [])
        useful_tags = [
            t for t in tags
            if t not in ("form-of", "alt-of", "abbreviation") and len(t) < 20
        ]
        tag_str = f"[{', '.join(useful_tags)}] " if useful_tags else ""

        parts.append(f"{num}. {tag_str}{gloss}")
        num += 1

    return "\n".join(parts)


def _build_examples(senses: list) -> str:
    """
    Gather example sentences from all senses.
    Returns a newline-joined string (at most 3 examples total).
    """
    examples = []
    for sense in senses:
        for ex in sense.get("examples", []):
            text = ex.get("text") or ex.get("example", "")
            text = _clean_text(text)
            if text and len(text) > 5:
                examples.append(f"• {text}")
            if len(examples) >= 3:
                break
        if len(examples) >= 3:
            break
    return "\n".join(examples)


def _is_us_english(entry: dict, senses: list) -> bool:
    """
    Return True if this entry is specifically marked as US English.
    Checks raw Wiktionary tags before any markup is removed.
    """
    # Check top-level tags on the entry
    entry_tags = entry.get("tags", [])
    if any(t in ("US", "American English", "en-us") for t in entry_tags):
        return True

    # Check each sense's tags and raw glosses for US markers
    us_patterns = re.compile(
        r"(\{\{US\}\}|\{\{en-us\}\}|\bUS\s+usage\b|American English)",
        re.IGNORECASE,
    )
    for sense in senses:
        # Check sense-level tags
        sense_tags = sense.get("tags", [])
        if any(t in ("US", "American English", "en-us") for t in sense_tags):
            return True
        # Check raw glosses for {{US}} etc. before cleanup
        for gloss in sense.get("raw_glosses", []):
            if us_patterns.search(gloss):
                return True

    return False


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
    print("    (This is ~2.4 GB — may take several minutes.)\n")

    start = time.time()

    def _progress(block_num, block_size, total_size):
        done = block_num * block_size
        if total_size > 0:
            pct = min(done / total_size * 100, 100)
            mb  = done / (1024 * 1024)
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
        print("[✗] Dump file not found. Run without --rebuild first.")
        sys.exit(1)

    print(f"[⚙] Building database: {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()

    # ── (Re)create table ──────────────────────────────────────────────────
    cur.execute("DROP TABLE IF EXISTS words")
    cur.execute("""
        CREATE TABLE words (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            word            TEXT    NOT NULL,
            part_of_speech  TEXT,
            definition      TEXT,
            definition_vi   TEXT,
            examples        TEXT,
            ipa             TEXT,
            is_us_english   BOOLEAN DEFAULT FALSE
        )
    """)
    conn.commit()

    inserted = 0
    skipped  = 0
    batch    = []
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

            # ── Language filter ──────────────────────────────────────────
            lang = entry.get("lang") or entry.get("lang_code", "")
            if lang != TARGET_LANG and lang != "en":
                continue

            word = entry.get("word", "").strip()
            if not word:
                continue

            pos = entry.get("pos", "").strip()

            # ── IPA (first US pronunciation if available, else first found) ──
            ipa = ""
            for sound in entry.get("sounds", []):
                if "ipa" in sound:
                    tags = sound.get("tags", [])
                    if not ipa or "US" in tags or "General-American" in tags:
                        ipa = sound["ipa"]

            # ── Definition + Examples ────────────────────────────────────
            senses     = entry.get("senses", [])
            definition = _build_definition(senses)
            examples   = _build_examples(senses)

            if not definition:
                skipped += 1
                continue

            # Detect US English BEFORE markup is cleaned
            is_us = _is_us_english(entry, senses)

            # definition_vi is intentionally empty — fill from your own source
            batch.append((word, pos, definition, "", examples, ipa, is_us))
            inserted += 1

            # ── Flush batch ──────────────────────────────────────────────
            if len(batch) >= BATCH_SIZE:
                cur.executemany(
                    "INSERT INTO words "
                    "(word, part_of_speech, definition, definition_vi, examples, ipa, is_us_english) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    batch,
                )
                conn.commit()
                batch.clear()

            if line_no % 50_000 == 0:
                print(f"    … processed {line_no:,} lines  |  {inserted:,} entries inserted")

    # ── Final flush ────────────────────────────────────────────────────────
    if batch:
        cur.executemany(
            "INSERT INTO words "
            "(word, part_of_speech, definition, definition_vi, examples, ipa, is_us_english) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            batch,
        )
        conn.commit()

    # ── Indexes ────────────────────────────────────────────────────────────
    print("\n    Creating indexes …")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_word ON words (word COLLATE NOCASE)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_us ON words (is_us_english)")
    conn.commit()
    conn.close()

    elapsed    = time.time() - start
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
    cur  = conn.cursor()
    test_words = ["hello", "run", "beautiful", "quickly"]
    print("[🔍] Quick verification:")
    for w in test_words:
        cur.execute(
            "SELECT part_of_speech, definition, examples, is_us_english FROM words WHERE word = ? LIMIT 1",
            (w,),
        )
        row = cur.fetchone()
        if row:
            pos_str = row[0] or "?"
            def_str = (row[1] or "")[:80].replace("\n", " | ")
            ex_str  = (row[2] or "")[:60].replace("\n", " / ")
            us_flag = " 🇺🇸" if row[3] else ""
            print(f"    ✓ {w:12s} ({pos_str}){us_flag}")
            print(f"             def: {def_str}")
            if ex_str:
                print(f"             ex:  {ex_str}")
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
    print()
    print("Tip: The 'definition_vi' column is empty by default.")
    print("     You can fill it from a Vietnamese dictionary source later.")
