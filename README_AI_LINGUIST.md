# AI Linguist - Desktop Grammar & Dictionary Tool

A lightweight desktop application that provides AI-powered dictionary lookup and grammatical analysis using Google's Gemini AI.

## ✨ Features

- **📖 Dictionary Lookup (`Ctrl+Q`)**: Instant definitions with IPA pronunciation, part of speech, examples, and synonyms
- **🔍 Grammar Analysis (`Ctrl+R`)**: Detailed sentence structure breakdown with formulas and vocabulary explanations
- **📋 Clipboard Integration**: Automatically captures selected text from any application
- **🪟 Floating GUI**: Clean, minimal interface that appears only when needed
- **🔄 API Key Rotation**: Multiple API keys support to handle rate limits
- **🔒 Single Instance**: Prevents duplicate processes

## 📋 Requirements

- Python 3.8+
- Windows OS
- Google Gemini API keys (get free keys at [Google AI Studio](https://aistudio.google.com/app/apikey))

## 🚀 Quick Start

### 1. Activate Virtual Environment
```bash
Grammar_check\Scripts\activate
```

### 2. Install Dependencies
```bash
pip install keyboard pyperclip google-genai
```

### 3. Configure API Keys
Open `grammar.py` and replace the API keys (lines 22-27):
```python
API_KEYS = [
    "YOUR_API_KEY_HERE",
]
```

### 4. Build Offline Dictionary (Optional but Recommended)
```bash
python setup_dictionary.py
```
This downloads the Wiktionary dump (~400 MB) and builds a local SQLite database so dictionary lookups work **instantly without any API call**. The AI is only used as a fallback.

### 5. Run the Application
```bash
python grammar.py
```

## 📖 Usage

| Action | Hotkey | Description |
|--------|--------|-------------|
| Dictionary Lookup | `Ctrl+Q` | Select a word → Press → Get definition |
| Grammar Analysis | `Ctrl+R` | Select a sentence → Press → Get analysis |
| Close Window | `ESC` | Hide the floating window |

### Example Output

**Dictionary Lookup:**
```
Word: ephemeral
IPA: [əˈfem(ə)rəl]
Part of Speech: adjective
Definition: Lasting for a very short time
Example: The ephemeral beauty of cherry blossoms
Synonyms: temporary, fleeting, short-lived
```

**Grammar Analysis:**
```
--- GRAMMAR ---
Name: Present Perfect Continuous
Formula: Subject + have/has + been + verb-ing
Usage: For actions that started in the past and continue now

--- VOCABULARY ---
• persistent (adjective): continuing firmly
```

## ⚙️ Configuration

### API Keys
- Add multiple keys to handle rate limits (429 errors)
- The app automatically rotates keys when one hits the limit
- Keep keys secret - don't commit to version control

### Customization
- Window size: Modify `window_width` and `window_height` in `grammar.py`
- Hotkeys: Change `'ctrl+q'` and `'ctrl+r'` in the `start_listener` function
- Model: Update `model='gemini-2.5-flash'` to use different Gemini models

## 🐛 Troubleshooting

| Problem | Solution |
|---------|----------|
| "No text selected" | Highlight text before pressing hotkey |
| API Error 429 | Add more API keys to the list |
| Hotkeys not responding | Run as Administrator |
| Window doesn't appear | Check if app is already running in system tray |

## 📁 Project Structure

```
Grammarc checker/
├── grammar.py              # Main application
├── setup_dictionary.py     # Offline dictionary builder
├── README.md               # Original documentation
├── README_AI_LINGUIST.md   # This file
├── Grammar_check/          # Virtual environment
└── grammar-and-vocabulary-practice-upper-intermediate-b2.pdf
```

## 🔐 Security Notice

⚠️ **Never share or commit your API keys!** The current implementation has hardcoded keys in `grammar.py`. For production use, consider:

```python
import os
API_KEYS = [os.getenv('GEMINI_API_KEY')]
```

## 📄 License

MIT License - Feel free to modify and distribute.

## 🙏 Credits

- Built with [Google Gemini AI](https://ai.google.dev/)
- GUI: Tkinter
- Hotkey handling: `keyboard` library
- Clipboard access: `pyperclip`
