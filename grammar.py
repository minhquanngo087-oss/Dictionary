import time
import sys
import socket
import keyboard
import pyperclip
import tkinter as tk
from tkinter import ttk
import threading
from google import genai
from google.genai import errors
try:
    from plyer import notification as plyer_notification
    PLYER_AVAILABLE = True
except ImportError:
    PLYER_AVAILABLE = False

# ==========================================
# 🛑 SINGLE INSTANCE LOCK 🛑
try:
    lock_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    lock_socket.bind(('127.0.0.1', 61234))
except socket.error:
    print("The AI Linguist is already running in the background. Closing duplicate...")
    sys.exit()
# ==========================================

# ==========================================
# 🛑 PUT YOUR API KEYS HERE 🛑
API_KEYS = [
    "AIzaSyDFG0q3Bqk4DaS5K2jgyZwzRLG3ebACAvI", 
    "AIzaSyAbmz5ys6OCfiOc7RvjG4a_6scCCN60DOE",
    "AIzaSyDpO8UAWmeo59NJzTAxeSuRg1RoTHXscDo",
    "AIzaSyDFG0q3Bqk4DaS5K2jgyZwzRLG3ebACAvI",
    "AIzaSyB8E9lVJe1JDcp0bLNg2Vw9agsStIXOo3g",
    "AIzaSyC3LCj_yn0wqY7LNkfaFK-fx1qyvVcCHgs" 
]
# ==========================================

current_key_idx = 0
last_hotkey_time = 0

class ModernLinguistGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("AI Linguist - English")
        self.root.resizable(False, False)

        window_width = 700
        window_height = 650
        self.center_window(window_width, window_height)

        self.root.attributes("-topmost", True)
        self.root.configure(bg="#0d0d1a")

        # Header with gradient-like effect
        self.header_frame = tk.Frame(self.root, bg="#1a1a3e", height=90)
        self.header_frame.pack(fill=tk.X, side=tk.TOP)
        self.header_frame.pack_propagate(False)

        # Header top accent line (cyan gradient effect)
        self.header_accent_top = tk.Canvas(
            self.header_frame,
            bg="#1a1a3e",
            highlightthickness=0,
            height=3
        )
        self.header_accent_top.pack(fill=tk.X)
        self.header_accent_top.create_rectangle(0, 0, window_width, 3, fill="#00ffff", outline="")

        # Title with icon
        self.title_label = tk.Label(
            self.header_frame,
            text="🎓 AI Linguist",
            font=("Segoe UI", 20, "bold"),
            bg="#1a1a3e",
            fg="#ffffff"
        )
        self.title_label.pack(pady=(12, 4), padx=30, anchor="w")

        # Subtitle
        self.subtitle_label = tk.Label(
            self.header_frame,
            text="Analyze English grammar",
            font=("Segoe UI", 10),
            bg="#1a1a3e",
            fg="#00d9ff"
        )
        self.subtitle_label.pack(pady=(0, 8), padx=30, anchor="w")

        # Status indicator with modern design
        self.status_frame = tk.Frame(self.header_frame, bg="#1a1a3e")
        self.status_frame.pack(anchor="w", padx=30, pady=(0, 8))

        self.status_dot = tk.Canvas(
            self.status_frame,
            bg="#1a1a3e",
            highlightthickness=0,
            width=14,
            height=14
        )
        self.status_dot.pack(side=tk.LEFT)
        # Glowing effect for status dot
        self.status_dot.create_oval(0, 0, 14, 14, fill="#00ff88", outline="#00ff88")
        self.status_dot.create_oval(2, 2, 12, 12, fill="#00ff88", outline="")

        self.status_label = tk.Label(
            self.status_frame,
            text="Ready • Press Alt+Q (Dictionary) / Alt+W (Grammar Analysis)",
            font=("Segoe UI", 9),
            bg="#1a1a3e",
            fg="#94a3b8"
        )
        self.status_label.pack(side=tk.LEFT, padx=10)

        # Bottom accent line for header
        self.header_accent_bottom = tk.Canvas(
            self.header_frame,
            bg="#1a1a3e",
            highlightthickness=0,
            height=2
        )
        self.header_accent_bottom.pack(fill=tk.X, side=tk.BOTTOM)
        self.header_accent_bottom.create_rectangle(0, 0, window_width, 2, fill="#6366f1", outline="")

        # Main content area with card-like design
        self.content_frame = tk.Frame(self.root, bg="#0d0d1a")
        self.content_frame.pack(expand=True, fill=tk.BOTH, padx=30, pady=25)

        # Text area with custom styling - raised card effect
        self.text_area = tk.Text(
            self.content_frame,
            wrap=tk.WORD,
            font=("Segoe UI", 11),
            bg="#161632",
            fg="#f0f0f0",
            relief=tk.FLAT,
            padx=28,
            pady=28,
            borderwidth=0,
            highlightthickness=0,
            spacing1=12,
            spacing2=8,
            selectbackground="#6366f1",
            selectforeground="#ffffff"
        )
        self.text_area.pack(expand=True, fill=tk.BOTH)

        # Modern Scrollbar with gradient appearance
        self.scrollbar = tk.Scrollbar(
            self.text_area,
            command=self.text_area.yview,
            bg="#161632",
            activebackground="#6366f1",
            troughcolor="#0d0d1a",
            width=14
        )
        self.text_area.config(yscrollcommand=self.scrollbar.set)

        # Footer with hotkey hints
        self.footer_frame = tk.Frame(self.root, bg="#1a1a3e", height=60)
        self.footer_frame.pack(fill=tk.X, side=tk.BOTTOM)
        self.footer_frame.pack_propagate(False)

        # Footer top accent line
        self.footer_accent = tk.Canvas(
            self.footer_frame,
            bg="#1a1a3e",
            highlightthickness=0,
            height=2
        )
        self.footer_accent.pack(fill=tk.X, side=tk.TOP)
        self.footer_accent.create_rectangle(0, 0, window_width, 2, fill="#6366f1", outline="")

        self.hotkey_label = tk.Label(
            self.footer_frame,
            text="Alt+Q: Dictionary  |  Alt+W: Grammar Analysis  |  ESC: Hide Window",
            font=("Segoe UI", 9),
            bg="#1a1a3e",
            fg="#64748b"
        )
        self.hotkey_label.pack(pady=20)

        self.root.bind("<Escape>", self.hide_window)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_window)

    def center_window(self, width, height):
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width // 2) - (width // 2)
        y = (screen_height // 2) - (height // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def hide_window(self, event=None):
        self.root.withdraw()

    def show_result(self, title, content):
        self.root.after(0, lambda: self._safe_update_ui(title, content))
        # Fire Windows notification when a real result arrives (not loading messages)
        loading_states = {"Looking up...", "Analyzing...", "Error"}
        if title not in loading_states:
            self._fire_notification(title, content)

    def _fire_notification(self, title, body):
        """Show a Windows toast notification with structured content."""
        import re, subprocess

        # --- Strip all markup tags from body ---
        clean = re.sub(r'<[^>]+>', '', body).strip()

        # --- Build smart notification lines based on title type ---
        if title == "AI Dictionary":
            # Extract Word and Definition lines
            word_match   = re.search(r'Word\s*:\s*(.+)', clean, re.IGNORECASE)
            ipa_match    = re.search(r'IPA\s*:\s*(.+)', clean, re.IGNORECASE)
            def_match    = re.search(r'Definition\s*:\s*(.+)', clean, re.IGNORECASE)
            part_match   = re.search(r'Part of Speech\s*:\s*(.+)', clean, re.IGNORECASE)
            ex_match     = re.search(r'Example\s*:\s*(.+)', clean, re.IGNORECASE)
            syn_match    = re.search(r'Synonyms?\s*:\s*(.+)', clean, re.IGNORECASE)

            word = word_match.group(1).strip()   if word_match   else ""
            ipa  = ipa_match.group(1).strip()    if ipa_match    else ""
            pos  = part_match.group(1).strip()   if part_match   else ""
            defn = def_match.group(1).strip()    if def_match    else ""
            ex   = ex_match.group(1).strip()     if ex_match     else ""
            syn  = syn_match.group(1).strip()    if syn_match    else ""

            # Notification title: word + IPA + part of speech
            notif_title = f"📖 {word}"
            if ipa:  notif_title += f"  {ipa}"
            if pos:  notif_title += f"  · {pos}"

            # Notification body: definition + example + synonyms
            parts = []
            if defn: parts.append(f"Definition: {defn}")
            if ex:   parts.append(f"Example: {ex}")
            if syn:  parts.append(f"Synonyms: {syn}")
            notif_body = "\n".join(parts)

        elif title == "Structure Analysis":
            # Extract grammar structure name from "Name: ..." line
            name_match = re.search(r'Name\s*:\s*(.+)', clean, re.IGNORECASE)
            gram_name  = name_match.group(1).strip() if name_match else "Grammar Analysis"
            notif_title = f"📝 {gram_name}"
            # Get first useful non-empty line as body hint
            lines = [l.strip() for l in clean.splitlines() if l.strip() and "---" not in l]
            notif_body = "\n".join(lines[2:6]) if len(lines) > 2 else clean[:200]

        else:
            # Generic fallback
            notif_title = f"AI Linguist – {title}"
            notif_body  = clean[:200]

        # Escape quotes for PowerShell safety
        def _ps_escape(s):
            return s.replace("'", "\\'").replace('"', '`"').replace('\n', ' | ')

        safe_title = _ps_escape(notif_title)[:120]
        safe_body  = _ps_escape(notif_body)[:250]

        if PLYER_AVAILABLE:
            try:
                plyer_notification.notify(
                    title=notif_title[:80],
                    message=notif_body[:250],
                    app_name="AI Linguist",
                    timeout=6
                )
            except Exception:
                pass
        else:
            # Fallback: PowerShell WinRT toast (ToastText02 = title + body)
            try:
                ps_script = (
                    '[Windows.UI.Notifications.ToastNotificationManager, '
                    'Windows.UI.Notifications, ContentType=WindowsRuntime] | Out-Null; '
                    '$t = [Windows.UI.Notifications.ToastTemplateType]::ToastText02; '
                    '$xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent($t); '
                    f'$xml.GetElementsByTagName("text")[0].AppendChild($xml.CreateTextNode("{safe_title}")) | Out-Null; '
                    f'$xml.GetElementsByTagName("text")[1].AppendChild($xml.CreateTextNode("{safe_body}")) | Out-Null; '
                    '$toast = [Windows.UI.Notifications.ToastNotification]::new($xml); '
                    '[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("AI Linguist").Show($toast)'
                )
                subprocess.Popen(
                    ["powershell", "-WindowStyle", "Hidden", "-Command", ps_script],
                    creationflags=subprocess.CREATE_NO_WINDOW
                )
            except Exception:
                pass

    def _safe_update_ui(self, title, content):
        emoji_map = {
            "Looking up...": "🔍",
            "AI Dictionary": "📖",
            "Analyzing...": "⚙️",
            "Structure Analysis": "📝",
            "Error": "❌"
        }
        emoji = emoji_map.get(title, "✨")
        self.title_label.config(text=f"{emoji} {title}")

        self.status_label.config(text=f"Last action: {title}")
        self.status_dot.delete("all")
        # Animated glow effect for status
        self.status_dot.create_oval(0, 0, 14, 14, fill="#6366f1", outline="#6366f1")
        self.status_dot.create_oval(2, 2, 12, 12, fill="#00d9ff", outline="")

        self.text_area.config(state=tk.NORMAL)
        self.text_area.delete(1.0, tk.END)

        # Enhanced color scheme for English - Modern palette
        self.text_area.tag_configure("red_bold", foreground="#f87171", font=("Segoe UI", 11, "bold"))
        self.text_area.tag_configure("green_bold", foreground="#34d399", font=("Segoe UI", 11, "bold"))
        self.text_area.tag_configure("bold", font=("Segoe UI", 11, "bold"))
        self.text_area.tag_configure("heading", foreground="#fbbf24", font=("Segoe UI", 12, "bold"))
        self.text_area.tag_configure("cyan_accent", foreground="#22d3ee", font=("Segoe UI", 11, "bold"))
        self.text_area.tag_configure("purple_accent", foreground="#a78bfa", font=("Segoe UI", 11, "bold"))

        import re
        pattern = re.compile(r'(<red>.*?</red>|<green>.*?</green>|<b>.*?</b>)')
        parts = pattern.split(content)

        for part in parts:
            if part.startswith('<red>') and part.endswith('</red>'):
                self.text_area.insert(tk.END, part[5:-6], "red_bold")
            elif part.startswith('<green>') and part.endswith('</green>'):
                self.text_area.insert(tk.END, part[7:-8], "green_bold")
            elif part.startswith('<b>') and part.endswith('</b>'):
                self.text_area.insert(tk.END, part[3:-4], "bold")
            else:
                self.text_area.insert(tk.END, part)

        self.text_area.config(state=tk.DISABLED)
        self.root.after(3000, self._reset_status)
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def _reset_status(self):
        try:
            self.status_dot.delete("all")
            # Glowing green status dot
            self.status_dot.create_oval(0, 0, 14, 14, fill="#059669", outline="#059669")
            self.status_dot.create_oval(2, 2, 12, 12, fill="#00ff88", outline="")
            self.status_label.config(text="Ready • Press Q (Dictionary) / W (Grammar Analysis)")
        except:
            pass

# ---------------------------------------------------------------------------
# SQLite / Wiktionary offline dictionary
# ---------------------------------------------------------------------------
DB_PATH = os.path.expanduser("~/.local/share/dict-data/wiktionary.db")

def lookup_word_from_db(word):
    """
    Look up *word* in the local Wiktionary SQLite database.
    Returns a formatted string on success, or None when the word is absent
    or the DB file does not exist yet.
    """
    if not os.path.exists(DB_PATH):
        return None
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT part_of_speech, definition, ipa FROM words WHERE word LIKE ? LIMIT 10",
            (word,)
        )
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            return None

        lines = [f"Word: {word}"]
        ipa_added = False
        for pos, definition, ipa in rows:
            if ipa and not ipa_added:
                ipa_match = re.search(r'/[^/]+/', ipa)
                if ipa_match:
                    lines.append(f"IPA: {ipa_match.group(0)}")
                    ipa_added = True

            # Strip Wiktionary wiki-markup
            clean_def = re.sub(r'\{\{[^}]*\}\}', '', definition)
            clean_def = re.sub(r'\[\[([^\]|]*\|)?([^\]]*)\]\]', r'\2', clean_def)
            clean_def = re.sub(r'[{}]', '', clean_def).strip()

            if not clean_def or len(clean_def) < 2:
                continue

            lines.append(f"Part of Speech: {pos}")
            lines.append(f"Definition: {clean_def}")
            break  # only first valid definition

        return "\n".join(lines) if len(lines) > 1 else None
    except Exception:
        return None


def lookup_word(word):
    """DB-first lookup; falls back to Gemini AI when word is not in local DB."""
    db_result = lookup_word_from_db(word)
    if db_result:
        return db_result
    return lookup_word_with_ai(word)


def lookup_word_with_ai(word):
    global current_key_idx
    prompt = f"""
    Act as an English teacher. Provide a simple dictionary entry for the word "{word}", similar to the Cambridge Learner's Dictionary.
    IMPORTANT: Respond ENTIRELY in ENGLISH language, except for:
    - Keep the word itself, IPA phonetic pronunciation, and example sentences in English
    - Definitions and explanations should be in simple English

    Use clear, simple English vocabulary for the definition so it is easy to understand. Keep the explanation and the example short.
    Respond ONLY in this exact format:

    Word: {word}
    IPA: [Phonetic Pronunciation]
    Part of Speech: [Part of Speech in English]
    Definition: [Short, simple definition in English using easy words]
    Example: [One short, easy-to-understand example sentence in English]
    Synonyms: [2-3 simple synonyms in English]
    """
    for _ in range(len(API_KEYS)):
        try:
            client = genai.Client(api_key=API_KEYS[current_key_idx])
            response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
            return response.text.strip()
        except errors.APIError as e:
            if e.code == 429:
                current_key_idx = (current_key_idx + 1) % len(API_KEYS)
            else:
                return f"API Error: {e.message}"
        except Exception as e:
            return f"Network Error: {str(e)}"
    return "Error: All API keys exhausted."

def analyze_structure_with_ai(sentence):
    global current_key_idx
    prompt = f"""
You are an expert English grammar teacher. Analyze this sentence in detail.

📌 IMPORTANT RULES:
1. Keep ALL English content UNCHANGED:
   - The original sentence
   - Example sentences (must be in English)
   - Grammar symbols: S, V, O, N, Adj, Adv, Prep, V2, V3, BE, DO, etc.
   - The formula structure (+, -, ?)

2. Provide ALL explanations in English EXCEPT the translation:
   - Section headers
   - Grammatical function descriptions
   - Usage explanations
   - Vocabulary definitions

3. Use these EXACT color tags:
   - <green>(+)</green>, <green>(-)</green>, <green>(?)</green> for formula symbols
   - <red>core grammar</red> for main grammar point in formulas
   - <b>important</b> for labels and key terms

📋 Respond EXACTLY in this format:

--- GRAMMAR STRUCTURE ---
Name: <b>[Grammar structure name in English]</b>

General Rules:
<green>(+)</green> S + <red>[main verb form]</red> + O
    Example: [English example sentence]
<green>(-)</green> S + <red>[negative form]</red> + V + O
    Example: [English example sentence]
<green>(?)</green> [Question word] + <red>[auxiliary]</red> + S + V?
    Example: [English example sentence]

Exact Sentence Diagram:
[Symbol-based formula using S, V, O, N, Adj, Adv, Prep, V2, V3, BE, etc. Highlight main grammar in <red>...</red>]

--- SENTENCE ANALYSIS ---
• <b>"[English words]"</b> → [English explanation of grammatical function]
• <b>"[English words]"</b> → [English explanation of grammatical function]

--- TRANSLATE SENTENCE ---
[Provide a natural, accurate, and easy-to-understand translation of the entire English sentence into Vietnamese.]

--- USAGE ---
[English explanation of when to use this structure]

--- VOCABULARY ---
• <b>[Hard word]</b> (N/V/Adj/Adv): [English definition]

Sentence: "{sentence}"
"""

    for _ in range(len(API_KEYS)):
        try:
            client = genai.Client(api_key=API_KEYS[current_key_idx])
            response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
            return response.text.strip()
        except errors.APIError as e:
            if e.code == 429:
                current_key_idx = (current_key_idx + 1) % len(API_KEYS)
            else:
                return f"API Error: {e.message}"
        except Exception as e:
            return f"Network Error: {str(e)}"

    return "Error: All API keys exhausted."

def grab_clipboard_text():
    import keyboard as kb 
    kb.release('alt')
    kb.release('shift')
    time.sleep(0.15) 
    kb.send('shift+tab')
    time.sleep(0.15) 
    return pyperclip.paste().strip()

def process_dictionary_hotkey(gui):
    global last_hotkey_time
    if time.time() - last_hotkey_time < 1.0: return
    last_hotkey_time = time.time()

    text = grab_clipboard_text()
    if not text:
        return gui.show_result("Error", "No text selected!")
    import re
    words = re.findall(r'\b[a-zA-Z]+\b', text)
    if not words:
        return gui.show_result("Error", "No valid word found.")

    target_word = words[0]
    gui.show_result("Looking up...", f"Getting simple definition for:\n\n\"{target_word}\"")
    threading.Thread(target=lambda: gui.show_result("AI Dictionary", lookup_word_with_ai(target_word)), daemon=True).start()

def process_grammar_hotkey(gui):
    global last_hotkey_time
    if time.time() - last_hotkey_time < 1.0: return
    last_hotkey_time = time.time()

    text = grab_clipboard_text()
    if not text:
        return gui.show_result("Error", "No text selected!")
    gui.show_result("Analyzing...", f"Checking grammar for:\n\n\"{text}\"")
    threading.Thread(target=lambda: gui.show_result("Structure Analysis", analyze_structure_with_ai(text)), daemon=True).start()

def start_listener(gui):
    keyboard.add_hotkey('alt+q', lambda: process_dictionary_hotkey(gui))
    keyboard.add_hotkey('alt+w', lambda: process_grammar_hotkey(gui))
    keyboard.wait()

if __name__ == "__main__":
    print("Activating AI Linguist...")
    print("Press Alt+Q for Dictionary | Alt+W for Grammar Analysis")
    print("Press ESC to hide window.")

    gui = ModernLinguistGUI()
    gui.root.after(500, gui.root.deiconify)

    threading.Thread(target=start_listener, args=(gui,), daemon=True).start()
    gui.root.mainloop()