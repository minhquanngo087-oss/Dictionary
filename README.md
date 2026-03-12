# Grammar & Dictionary Lookup

A desktop application designed to provide quick dictionary lookups and advanced grammatical analysis using Gemini AI.

## Features

- **Local Dictionary Lookup (`Ctrl+Q`)**: Instantly look up word definitions and IPA transcriptions from a local Wiktionary database.
- **AI Grammar Analysis (`Ctrl+R`)**: Analyze the grammatical structure of any selected sentence using Google's Gemini AI.
- **Clipboard Integration**: Automatically grabs selected text from your clipboard.
- **Floating GUI**: A minimal, non-intrusive interface that appears only when needed.
- **API Key Rotation**: Supports multiple Gemini API keys to handle rate limits and ensure continuous service.

## Prerequisites

- **Python 3.x**
- **Google AI (Gemini) API Key(s)**: Required for grammar analysis.
- **Wiktionary XML Dump**: (e.g., `enwiktionary-latest-pages-articles.xml.bz2`) for the local dictionary.

## Installation

1. **Clone the repository** (or navigate to the project folder):
   ```bash
   cd "Grammarc checker"
   ```

2. **Set up a Virtual Environment**:
   ```bash
   python -m venv Grammar_check
   # Activate on Windows:
   Grammar_check\Scripts\activate
   ```

3. **Install Dependencies**:
   ```bash
   pip install spacy keyboard pyperclip google-genai
   python -m spacy download en_core_web_sm
   ```

4. **Prepare the Local Dictionary**:
   Ensure your Wiktionary XML dump is in the root folder, then run the parser:
   ```bash
   python parse_wiktionary.py
   ```
   This will generate `wiktionary.db`.

## Configuration

Open `grammar.py` and update the `API_KEYS` list with your valid Gemini API keys:

```python
API_KEYS = [
    "YOUR_API_KEY_1",
    "YOUR_API_KEY_2",
]
```

## Usage

1. **Start the Application**:
   ```bash
   python grammar.py
   ```

2. **Dictionary Lookup**:
   - Highlight a word in any application.
   - Press `Ctrl+Q`.
   - The definition will appear in a floating window.

3. **Grammar Analysis**:
   - Highlight a sentence in any application.
   - Press `Ctrl+R`.
   - Gemini will analyze the sentence structure and display the results.
