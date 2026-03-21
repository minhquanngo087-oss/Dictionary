# AI Linguist — Desktop Grammar & Dictionary Tool

A lightweight Windows desktop app that provides **instant word lookup** and **AI-powered grammar analysis** using Google Gemini and a local offline dictionary.

---

## ✨ Features

- **📖 Dictionary — DB mode (`Ctrl+Shift+Q`)**: Looks up the local Wiktionary SQLite database first (instant, offline). Falls back to Gemini AI if the word isn't found.
- **🤖 Dictionary — AI mode (`Ctrl+M`)**: Sends the word directly to Gemini API, bypassing the local DB. Always returns a modern, clean definition.
- **🔍 Grammar Analysis (`Alt+Shift+W`)**: Deep sentence analysis — tense, formula, diagram, vocabulary, and Vietnamese translation.
- **🪟 Floating Popup**: Results appear in a small corner popup (main window stays hidden). Auto-closes after 12 seconds. **Hover to pause** the timer.
- **🔄 API Key Rotation**: Automatically rotates through multiple Gemini keys on rate-limit (429) errors.
- **🔒 Single Instance**: Prevents duplicate processes.

---

## 📋 Requirements

- Python 3.8+
- Windows 10/11
- Google Gemini API key(s) — get free keys at [Google AI Studio](https://aistudio.google.com/app/apikey)

---

## 🚀 Quick Start

### 1. Activate Virtual Environment
```bash
Grammar_check\Scripts\activate
```

### 2. Install Dependencies
```bash
pip install pynput pyperclip google-genai
```

### 3. Configure API Keys
Open `grammar.py` and replace the placeholder keys:
```python
API_KEYS = [
    "YOUR_GEMINI_API_KEY_1",
    "YOUR_GEMINI_API_KEY_2",   # optional, for rotation
]
```

### 4. Build Offline Dictionary (Recommended)
```bash
python setup_dictionary.py
```
Downloads the Wiktionary dump (~400 MB) and builds a local SQLite database (`wiktionary.db`). Once built, `Ctrl+Shift+Q` lookups are instant and don't use any API quota.

### 5. Run
```bash
python grammar.py
```

---

## ⌨️ Hotkeys

| Hotkey | Action | Data source |
|--------|--------|-------------|
| `Ctrl+Shift+Q` | Dictionary lookup | Local DB → Gemini AI fallback |
| `Ctrl+M` | Dictionary lookup (AI only) | Gemini API directly |
| `Alt+Shift+W` | Grammar analysis | Gemini API |
| `Ctrl+Alt+X` | Quit app | — |
| `ESC` | Hide popup / window | — |

**How to use:** Select/highlight a word or sentence in any application → press the hotkey.

---

## 📖 Example Output

**Dictionary (`Ctrl+Shift+Q` or `Ctrl+M`):**
```
Word: ephemeral
IPA: /ɪˈfemərəl/
Part of Speech: adjective
Vietnamese: tồn tại ngắn ngủi
Definition: Lasting for only a short time.
Example: The ephemeral nature of social media trends makes long-term planning difficult.
```

**Grammar Analysis (`Alt+Shift+W`):**
```
--- GRAMMAR STRUCTURE ---
Name: Present Perfect Continuous
(+) S + have/has + been + V-ing
(-) S + haven't/hasn't + been + V-ing
(?) Have/Has + S + been + V-ing?

--- SENTENCE ANALYSIS ---
• "have been studying" → Present perfect continuous verb phrase

--- TRANSLATE SENTENCE ---
Tôi đã đang học tiếng Anh được ba năm.
```

---

## ⚙️ Configuration

| Setting | Location | Default |
|---------|----------|---------|
| API keys | Top of `grammar.py` | — |
| AI model | `lookup_word_with_ai()` / `analyze_structure_with_ai()` | `gemini-2.5-flash` |
| Popup auto-close delay | `show_result()` → `auto_close_ms` | `12000` ms |

---

## 🐛 Troubleshooting

| Problem | Solution |
|---------|----------|
| "No text selected" | Highlight text **before** pressing hotkey |
| API Error 429 | Add more API keys to `API_KEYS` list |
| Hotkeys not responding | Run terminal as Administrator |
| Popup doesn't appear | Check taskbar — app may already be running |
| `wiktionary.db` missing | Run `python setup_dictionary.py` first |

---

## 📁 Project Structure

```
Grammarc checker/
├── grammar.py              # Main application
├── setup_dictionary.py     # Wiktionary DB builder
├── wiktionary.db           # SQLite offline dictionary (after setup)
├── README_AI_LINGUIST.md   # This file
└── Grammar_check/          # Python virtual environment
```

---

## 🔐 Security

⚠️ **Never commit API keys to version control.**  
Use environment variables for production:
```python
import os
API_KEYS = [os.getenv("GEMINI_API_KEY")]
```

---

## 📄 License

MIT — free to use, modify, and distribute.

## 🙏 Credits

- AI: [Google Gemini](https://ai.google.dev/)
- Offline dictionary data: [Wiktionary](https://www.wiktionary.org/)
- GUI: Tkinter (Python standard library)
- Hotkeys: `pynput`
- Clipboard: `pyperclip`
