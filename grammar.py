import time
import os
import sqlite3
import re
import sys
import socket
# keyboard module removed - it installs global hooks that consume SendInput keystrokes
import pyperclip
import tkinter as tk
from tkinter import ttk
import threading
from google import genai
from google.genai import errors
from pynput import keyboard as pynput_keyboard, mouse
try:
    from plyer import notification as plyer_notification
    PLYER_AVAILABLE = True
except ImportError:
    PLYER_AVAILABLE = False

# Global state for pynput hotkey detection
alt_pressed = False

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
# 🛑 API KEY MANAGEMENT 🛑
API_KEYS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "api_keys.txt")

_DEFAULT_KEYS = [
    "AIzaSyB2To5NhDfPh3Q6kA_W5BNtCPBcOM0Ztc8",
    "AIzaSyCWM6_GVbZJJRe63nduLZ31JyEWQbnOZ-M",
    "AIzaSyB4z2LVXgrjIrmOnTDQSHeP2BhC-FDxL6c",
    "AIzaSyB9FdsKV0VVQDCmuiLtz0Fj_8v8CJ1sRAw"
]

def load_api_keys():
    """Load API keys from file, fall back to defaults."""
    if os.path.exists(API_KEYS_FILE):
        try:
            with open(API_KEYS_FILE, "r", encoding="utf-8") as f:
                keys = [line.strip() for line in f if line.strip() and not line.strip().startswith("#")]
            if keys:
                return keys
        except Exception:
            pass
    return list(_DEFAULT_KEYS)

def save_api_keys(keys_list):
    """Save API keys to file."""
    with open(API_KEYS_FILE, "w", encoding="utf-8") as f:
        f.write("# API Keys - one per line\n")
        for key in keys_list:
            f.write(key + "\n")

API_KEYS = load_api_keys()
# ==========================================

current_key_idx = 0
last_hotkey_time = 0

class ModernLinguistGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("AI Linguist - English")
        self.root.resizable(False, False)

        # Default window size (for grammar analysis)
        self.window_width = 900
        self.window_height = 750
        self.center_window(self.window_width, self.window_height)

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
        self.header_accent_top.create_rectangle(0, 0, self.window_width, 3, fill="#00ffff", outline="")

        # Title with icon
        self.title_label = tk.Label(
            self.header_frame,
            text="📝 Grammar Analysis",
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
            text="Ready • Ctrl+Shift+Q (Dictionary) / Alt+Shift+W (Grammar)",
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
        self.header_accent_bottom.create_rectangle(0, 0, self.window_width, 2, fill="#6366f1", outline="")

        # ═══════════════════════════════════════════════════════════════
        # API KEY SETTINGS PANEL (collapsible)
        # ═══════════════════════════════════════════════════════════════
        self._api_panel_open = False

        # Toggle button row
        self.api_toggle_frame = tk.Frame(self.root, bg="#0d0d1a")
        self.api_toggle_frame.pack(fill=tk.X, padx=30, pady=(12, 0))

        self.api_toggle_btn = tk.Label(
            self.api_toggle_frame,
            text="⚙️  API Keys  ▸",
            font=("Segoe UI", 10, "bold"),
            fg="#6366f1", bg="#0d0d1a",
            cursor="hand2"
        )
        self.api_toggle_btn.pack(side=tk.LEFT)
        self.api_toggle_btn.bind("<Button-1>", lambda e: self._toggle_api_panel())

        self.api_key_count_label = tk.Label(
            self.api_toggle_frame,
            text=f"  ({len(API_KEYS)} keys loaded)",
            font=("Segoe UI", 9),
            fg="#475569", bg="#0d0d1a"
        )
        self.api_key_count_label.pack(side=tk.LEFT)

        # Collapsible panel
        self.api_panel = tk.Frame(self.root, bg="#161632")
        # Not packed yet — hidden by default

        # Panel inner content
        api_inner = tk.Frame(self.api_panel, bg="#161632")
        api_inner.pack(fill=tk.BOTH, expand=True, padx=16, pady=12)

        tk.Label(api_inner, text="Enter API keys (one per line):",
                 font=("Segoe UI", 9), fg="#94a3b8", bg="#161632",
                 anchor="w").pack(fill=tk.X, pady=(0, 6))

        # Textarea frame with scrollbar
        api_text_frame = tk.Frame(api_inner, bg="#0d0d1a")
        api_text_frame.pack(fill=tk.BOTH, expand=True)

        self.api_textarea = tk.Text(
            api_text_frame, wrap=tk.NONE, font=("Consolas", 10),
            bg="#0d0d1a", fg="#e2e8f0", relief=tk.FLAT,
            padx=10, pady=8, borderwidth=0, highlightthickness=1,
            highlightcolor="#6366f1", highlightbackground="#334155",
            insertbackground="#6366f1", height=5,
            selectbackground="#6366f1", selectforeground="#ffffff"
        )
        api_scrollbar_y = tk.Scrollbar(
            api_text_frame, command=self.api_textarea.yview,
            bg="#161632", activebackground="#6366f1",
            troughcolor="#0d0d1a", width=10
        )
        api_scrollbar_x = tk.Scrollbar(
            api_text_frame, orient=tk.HORIZONTAL,
            command=self.api_textarea.xview,
            bg="#161632", activebackground="#6366f1",
            troughcolor="#0d0d1a", width=10
        )
        self.api_textarea.config(
            yscrollcommand=api_scrollbar_y.set,
            xscrollcommand=api_scrollbar_x.set
        )
        api_scrollbar_y.pack(side=tk.RIGHT, fill=tk.Y)
        api_scrollbar_x.pack(side=tk.BOTTOM, fill=tk.X)
        self.api_textarea.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Load current keys into textarea
        self.api_textarea.insert(tk.END, "\n".join(API_KEYS))

        # Button row
        api_btn_frame = tk.Frame(api_inner, bg="#161632")
        api_btn_frame.pack(fill=tk.X, pady=(10, 0))

        self.api_save_btn = tk.Label(
            api_btn_frame,
            text="  💾 Save Keys  ",
            font=("Segoe UI", 10, "bold"),
            fg="#ffffff", bg="#6366f1",
            cursor="hand2", padx=16, pady=6
        )
        self.api_save_btn.pack(side=tk.LEFT)
        self.api_save_btn.bind("<Button-1>", lambda e: self._save_api_keys())
        self.api_save_btn.bind("<Enter>", lambda e: self.api_save_btn.config(bg="#818cf8"))
        self.api_save_btn.bind("<Leave>", lambda e: self.api_save_btn.config(bg="#6366f1"))

        self.api_status_label = tk.Label(
            api_btn_frame,
            text="",
            font=("Segoe UI", 9),
            fg="#22c55e", bg="#161632"
        )
        self.api_status_label.pack(side=tk.LEFT, padx=12)

        # ═══════════════════════════════════════════════════════════════

        # Main content area with card-like design
        self.content_frame = tk.Frame(self.root, bg="#0d0d1a")
        self.content_frame.pack(expand=True, fill=tk.BOTH, padx=30, pady=(12, 25))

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
        self.footer_accent.create_rectangle(0, 0, self.window_width, 2, fill="#6366f1", outline="")

        self.hotkey_label = tk.Label(
            self.footer_frame,
            text="Ctrl+Shift+Q: Dictionary  |  Alt+Shift+W: Grammar  |  ESC: Hide",
            font=("Segoe UI", 9),
            bg="#1a1a3e",
            fg="#64748b"
        )
        self.hotkey_label.pack(pady=20)

        self.root.bind("<Escape>", self.hide_window)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_window)

    def _toggle_api_panel(self):
        """Toggle the API key settings panel open/closed."""
        if self._api_panel_open:
            self.api_panel.pack_forget()
            self.api_toggle_btn.config(text="⚙️  API Keys  ▸")
            self._api_panel_open = False
        else:
            # Pack after toggle frame, before content frame
            self.api_panel.pack(after=self.api_toggle_frame, fill=tk.X, padx=30, pady=(6, 0))
            self.api_toggle_btn.config(text="⚙️  API Keys  ▾")
            self._api_panel_open = True

    def _save_api_keys(self):
        """Save API keys from textarea to file and reload."""
        global API_KEYS
        raw = self.api_textarea.get("1.0", tk.END)
        keys = [line.strip() for line in raw.split("\n") if line.strip() and not line.strip().startswith("#")]
        if not keys:
            self.api_status_label.config(text="⚠️ No keys entered!", fg="#f87171")
            return
        save_api_keys(keys)
        API_KEYS = keys
        self.api_key_count_label.config(text=f"  ({len(keys)} keys loaded)")
        self.api_status_label.config(text=f"✅ Saved {len(keys)} keys!", fg="#22c55e")
        # Clear status after 3s
        self.root.after(3000, lambda: self.api_status_label.config(text=""))

    def center_window(self, width, height):
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width // 2) - (width // 2)
        y = (screen_height // 2) - (height // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def hide_window(self, event=None):
        self.root.withdraw()

    def show_result(self, title, content):
        """Show result — dictionary & grammar both use floating popups."""
        is_dictionary = (title in {"AI Dictionary", "Looking up...", "Dictionary Error"}) or \
                        (title == "Error" and ("No text selected" in content or "No valid word" in content))
        is_grammar = title in {"Structure Analysis", "Grammar Analyzing..."}

        if is_dictionary:
            if title == "Looking up...":
                self.root.after(0, self.root.withdraw)
                self.root.after(0, lambda t=title, c=content: self._show_loading_popup(t, c))
            else:
                self.root.after(0, self.root.withdraw)
                self.root.after(0, lambda t=title, c=content: self._show_dict_popup(t, c))
        elif is_grammar:
            self.root.after(0, self.root.withdraw)
            self.root.after(0, lambda t=title, c=content: self._show_grammar_popup(t, c))
        elif title == "Analyzing...":
            # Show loading popup for grammar too
            self.root.after(0, self.root.withdraw)
            self.root.after(0, lambda t=title, c=content: self._show_loading_popup(t, c))
        else:
            self.root.after(0, lambda: self._safe_update_ui(title, content))

    def _show_loading_popup(self, title, body):
        """Show a small loading indicator popup while word is being looked up."""
        if hasattr(self, '_dict_popup') and self._dict_popup:
            try: self._dict_popup.destroy()
            except: pass
            self._dict_popup = None

        popup = tk.Toplevel(self.root)
        popup.overrideredirect(True)
        popup.attributes("-topmost", True)
        popup.attributes("-alpha", 0.9)
        popup.configure(bg="#1e293b")
        self._dict_popup = popup

        frame = tk.Frame(popup, bg="#1e293b")
        frame.pack(padx=14, pady=10)
        tk.Label(frame, text="🔍  Looking up...", font=("Segoe UI", 12),
                 fg="#94a3b8", bg="#1e293b").pack()

        popup.update_idletasks()
        sw = popup.winfo_screenwidth()
        x = sw - popup.winfo_reqwidth() - 24
        popup.geometry(f"+{x}+60")

    def _show_dict_popup(self, title, body):
        """Show a beautiful floating popup card with dictionary result."""
        import re

        # ── Parse content ──────────────────────────────────────────────
        clean = re.sub(r'<[^>]+>', '', body).strip()
        clean = re.sub(r'```.*?```', '', clean, flags=re.DOTALL)

        word_match = re.search(r'Word\s*:\s*(.+?)(?:\n|$)', clean, re.IGNORECASE)
        viet_match = re.search(r'Vietnamese\s*:\s*(.+?)(?:\n|$)', clean, re.IGNORECASE)
        pos_match  = re.search(r'Part of Speech\s*:\s*(.+?)(?:\n|$)', clean, re.IGNORECASE)
        def_match  = re.search(r'Definition\s*:\s*(.+?)(?:\n\n|\nIPA|\nPart|\nViet|\nExamp|$)',
                                clean, re.IGNORECASE | re.DOTALL)
        ipa_match  = re.search(r'IPA\s*:\s*(.+?)(?:\n|$)', clean, re.IGNORECASE)
        ex_match   = re.search(r'Examples?\s*:\s*(.+?)(?:\n\s*\n|$)', clean, re.IGNORECASE | re.DOTALL)

        word = word_match.group(1).strip() if word_match else "Word"
        viet = viet_match.group(1).strip() if viet_match else ""
        pos  = pos_match.group(1).strip() if pos_match else ""
        ipa  = ipa_match.group(1).strip() if ipa_match else ""

        # Clean definition: strip leading numbers like "1." or "[countable]" bracketed labels,
        # then take only the first sentence
        raw_def = def_match.group(1).strip() if def_match else clean[:300]
        raw_def = re.sub(r'^\d+\.\s*', '', raw_def)                   # remove "1. "
        raw_def = re.sub(r'^\[[^\]]{1,40}\]\s*', '', raw_def)        # remove "[countable] "
        raw_def = re.sub(r'\([^)]{1,30}\)\s*', '', raw_def)          # remove "(obsolete) "
        # Take first sentence (up to first period/newline)
        first_sent = re.split(r'(?<=[.!?])\s+|\n', raw_def)[0].strip()
        defn = first_sent if first_sent else raw_def[:200]

        # Example: first non-empty line / bullet only
        ex = ""
        if ex_match:
            ex_raw = ex_match.group(1).strip()
            for line in ex_raw.splitlines():
                line = line.lstrip('•-* ').strip()
                if line:
                    ex = line
                    break
            # Cap at 120 chars
            if len(ex) > 120:
                ex = ex[:117] + "…"

        pos_map = {"noun": "n.", "verb": "v.", "adjective": "adj.",
                   "adverb": "adv.", "preposition": "prep.", "pronoun": "pron."}
        short_pos = pos_map.get(pos.lower(), pos)

        # ── Destroy previous popup if still open ──────────────────────
        if hasattr(self, '_dict_popup') and self._dict_popup:
            try: self._dict_popup.destroy()
            except: pass
            self._dict_popup = None

        # ── Create Toplevel ────────────────────────────────────────────
        popup = tk.Toplevel(self.root)
        popup.overrideredirect(True)          # no title bar
        popup.attributes("-topmost", True)
        popup.attributes("-alpha", 0.97)
        popup.configure(bg="#0f172a")
        self._dict_popup = popup

        W = 420

        # ── Outer frame (card) ─────────────────────────────────────────
        card = tk.Frame(popup, bg="#1e293b", relief="flat", bd=0)
        card.pack(padx=2, pady=2, fill="both", expand=True)

        # Accent top bar
        tk.Frame(card, bg="#6366f1", height=4).pack(fill="x")

        inner = tk.Frame(card, bg="#1e293b")
        inner.pack(padx=18, pady=14, fill="both", expand=True)

        # Word + POS
        header = tk.Frame(inner, bg="#1e293b")
        header.pack(fill="x", pady=(0, 4))
        tk.Label(header, text=word, font=("Segoe UI", 20, "bold"),
                 fg="#f8fafc", bg="#1e293b", anchor="w").pack(side="left")
        if short_pos:
            tk.Label(header, text=f" {short_pos}", font=("Segoe UI", 12, "italic"),
                     fg="#94a3b8", bg="#1e293b").pack(side="left", pady=(6, 0))

        # IPA + Vietnamese
        sub = tk.Frame(inner, bg="#1e293b")
        sub.pack(fill="x", pady=(0, 8))
        if ipa:
            tk.Label(sub, text=ipa, font=("Segoe UI", 11),
                     fg="#67e8f9", bg="#1e293b", anchor="w").pack(side="left")
        if viet:
            sep = "  •  " if ipa else ""
            tk.Label(sub, text=f"{sep}{viet}", font=("Segoe UI", 11, "bold"),
                     fg="#a78bfa", bg="#1e293b", anchor="w").pack(side="left")

        # Divider
        tk.Frame(inner, bg="#334155", height=1).pack(fill="x", pady=(0, 10))

        # Definition
        def_lbl = tk.Label(inner, text=defn, font=("Segoe UI", 11),
                           fg="#e2e8f0", bg="#1e293b",
                           wraplength=W - 40, justify="left", anchor="w")
        def_lbl.pack(fill="x", pady=(0, 8))

        # Example
        if ex:
            ex_frame = tk.Frame(inner, bg="#0f172a", bd=0)
            ex_frame.pack(fill="x", pady=(0, 6))
            tk.Label(ex_frame, text="Example", font=("Segoe UI", 9, "bold"),
                     fg="#fbbf24", bg="#0f172a", anchor="w").pack(fill="x", padx=10, pady=(6, 2))
            tk.Label(ex_frame, text=ex, font=("Segoe UI", 10, "italic"),
                     fg="#94a3b8", bg="#0f172a",
                     wraplength=W - 60, justify="left", anchor="w").pack(fill="x", padx=10, pady=(0, 8))

        # Close hint
        tk.Label(inner, text="Click anywhere to close  ·  auto-closes in 12s",
                 font=("Segoe UI", 8), fg="#475569", bg="#1e293b").pack(anchor="e", pady=(4, 0))

        # ── Position: top-right corner ─────────────────────────────────
        popup.update_idletasks()
        sw = popup.winfo_screenwidth()
        pw = popup.winfo_reqwidth()
        ph = popup.winfo_reqheight()
        x = sw - pw - 24
        y = 60
        popup.geometry(f"+{x}+{y}")

        # ── Slide-in animation ─────────────────────────────────────────
        popup.attributes("-alpha", 0.0)
        def _fade_in(step=0):
            if step <= 10:
                popup.attributes("-alpha", step / 10)
                popup.after(20, lambda: _fade_in(step + 1))
        _fade_in()

        # ── Auto-close after 12 s ──────────────────────────────────────
        def _close():
            try:
                def _fade_out(step=10):
                    if step >= 0:
                        try:
                            popup.attributes("-alpha", step / 10 * 0.97)
                            popup.after(30, lambda: _fade_out(step - 1))
                        except: pass
                    else:
                        try: popup.destroy()
                        except: pass
                _fade_out()
            except: pass

        self._popup_close_id = popup.after(12000, _close)

        # ── Hover: pause / resume auto-close ──────────────────────────
        def _on_enter(e):
            """Mouse entered popup: cancel the auto-close timer."""
            try: popup.after_cancel(self._popup_close_id)
            except: pass

        def _on_leave(e):
            """Mouse left popup: restart 12-s timer."""
            try: popup.after_cancel(self._popup_close_id)
            except: pass
            self._popup_close_id = popup.after(12000, _close)

        def _bind_hover(w):
            w.bind("<Enter>", _on_enter)
            w.bind("<Leave>", _on_leave)
            for ch in w.winfo_children(): _bind_hover(ch)
        _bind_hover(popup)

        # ── Click to close ─────────────────────────────────────────────
        def _on_click(e):
            try: popup.after_cancel(self._popup_close_id)
            except: pass
            _close()

        for widget in popup.winfo_children() + [popup]:
            widget.bind("<Button-1>", _on_click)
        # also bind inner widgets
        def _bind_all(w):
            w.bind("<Button-1>", _on_click)
            for ch in w.winfo_children(): _bind_all(ch)
        _bind_all(popup)

    def _show_grammar_popup(self, title, body):
        """Show a beautiful floating popup card with grammar analysis result."""
        import re

        # ── Destroy previous popups ──────────────────────────────────────
        if hasattr(self, '_dict_popup') and self._dict_popup:
            try: self._dict_popup.destroy()
            except: pass
            self._dict_popup = None
        if hasattr(self, '_grammar_popup') and self._grammar_popup:
            try: self._grammar_popup.destroy()
            except: pass
            self._grammar_popup = None

        # ── Create Toplevel ────────────────────────────────────────────
        popup = tk.Toplevel(self.root)
        popup.overrideredirect(True)
        popup.attributes("-topmost", True)
        popup.attributes("-alpha", 0.0)
        popup.configure(bg="#0f172a")
        self._grammar_popup = popup

        W = 620
        MAX_H = 700

        # ── Outer card frame ───────────────────────────────────────────
        card = tk.Frame(popup, bg="#1e293b", relief="flat", bd=0)
        card.pack(padx=2, pady=2, fill="both", expand=True)

        # Accent top bar (gradient-like)
        accent = tk.Canvas(card, bg="#1e293b", highlightthickness=0, height=4)
        accent.pack(fill="x")
        accent.create_rectangle(0, 0, W, 4, fill="#6366f1", outline="")

        # ── Header ─────────────────────────────────────────────────────
        header = tk.Frame(card, bg="#1e293b")
        header.pack(fill="x", padx=20, pady=(12, 0))
        tk.Label(header, text="📝 Grammar Analysis", font=("Segoe UI", 16, "bold"),
                 fg="#f8fafc", bg="#1e293b", anchor="w").pack(side="left")

        # Divider
        tk.Frame(card, bg="#334155", height=1).pack(fill="x", padx=18, pady=(8, 0))

        # ── Scrollable content area ────────────────────────────────────
        content_frame = tk.Frame(card, bg="#1e293b")
        content_frame.pack(fill="both", expand=True, padx=2, pady=2)

        text_widget = tk.Text(
            content_frame, wrap=tk.WORD, font=("Segoe UI", 10),
            bg="#1e293b", fg="#e2e8f0", relief=tk.FLAT,
            padx=18, pady=14, borderwidth=0, highlightthickness=0,
            spacing1=6, spacing2=4,
            selectbackground="#6366f1", selectforeground="#ffffff",
            cursor="arrow", width=65, height=30
        )

        scrollbar = tk.Scrollbar(content_frame, command=text_widget.yview,
                                 bg="#1e293b", activebackground="#6366f1",
                                 troughcolor="#0f172a", width=10)
        text_widget.config(yscrollcommand=scrollbar.set)

        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # ── Configure text tags ────────────────────────────────────────
        text_widget.tag_configure("section_grammar",   foreground="#fbbf24", font=("Segoe UI", 12, "bold"), spacing1=14)
        text_widget.tag_configure("section_analysis",  foreground="#22d3ee", font=("Segoe UI", 12, "bold"), spacing1=14)
        text_widget.tag_configure("section_translate",  foreground="#c084fc", font=("Segoe UI", 12, "bold"), spacing1=14)
        text_widget.tag_configure("section_usage",     foreground="#34d399", font=("Segoe UI", 12, "bold"), spacing1=14)
        text_widget.tag_configure("section_vocab",     foreground="#60a5fa", font=("Segoe UI", 12, "bold"), spacing1=14)
        text_widget.tag_configure("red_bold",   foreground="#f87171", font=("Segoe UI", 10, "bold"))
        text_widget.tag_configure("green_bold",  foreground="#34d399", font=("Segoe UI", 10, "bold"))
        text_widget.tag_configure("bold",        foreground="#f8fafc", font=("Segoe UI", 10, "bold"))
        text_widget.tag_configure("formula",     foreground="#cbd5e1", font=("Consolas", 10))
        text_widget.tag_configure("normal",      foreground="#cbd5e1", font=("Segoe UI", 10))
        text_widget.tag_configure("divider",     foreground="#475569", font=("Segoe UI", 8))

        # ── Parse and render content ───────────────────────────────────
        section_map = {
            "GRAMMAR STRUCTURE": "section_grammar",
            "SENTENCE ANALYSIS": "section_analysis",
            "TRANSLATE SENTENCE": "section_translate",
            "TRANSLATION":       "section_translate",
            "USAGE":             "section_usage",
            "VOCABULARY":        "section_vocab",
        }
        section_emoji = {
            "GRAMMAR STRUCTURE": "🏗️",
            "SENTENCE ANALYSIS": "📊",
            "TRANSLATE SENTENCE": "🌏",
            "TRANSLATION":       "🌏",
            "USAGE":             "💡",
            "VOCABULARY":        "📚",
        }

        color_pattern = re.compile(r'(<red>.*?</red>|<green>.*?</green>|<b>.*?</b>)')
        section_pattern = re.compile(r'^---\s*(.+?)\s*---\s*$')

        lines = body.split('\n')
        for line in lines:
            stripped = line.strip()

            # Section headers
            sec_m = section_pattern.match(stripped)
            if sec_m:
                sec_name = sec_m.group(1).strip().upper()
                tag = section_map.get(sec_name, "section_grammar")
                emoji = section_emoji.get(sec_name, "📌")
                text_widget.insert(tk.END, "\n")
                text_widget.insert(tk.END, f"{'━' * 50}\n", "divider")
                text_widget.insert(tk.END, f"{emoji}  {sec_name}\n", tag)
                continue

            # Lines with color tags
            parts = color_pattern.split(line)
            has_color = len(parts) > 1

            for part in parts:
                if part.startswith('<red>') and part.endswith('</red>'):
                    text_widget.insert(tk.END, part[5:-6], "red_bold")
                elif part.startswith('<green>') and part.endswith('</green>'):
                    text_widget.insert(tk.END, part[7:-8], "green_bold")
                elif part.startswith('<b>') and part.endswith('</b>'):
                    text_widget.insert(tk.END, part[3:-4], "bold")
                else:
                    # Formula lines (contain S +, V +, WILL, etc.)
                    is_formula = has_color and any(kw in part for kw in [' + ', ' S ', ' V ', ' O'])
                    text_widget.insert(tk.END, part, "formula" if is_formula else "normal")

            text_widget.insert(tk.END, "\n")

        text_widget.config(state=tk.DISABLED)

        # ── Footer hint ────────────────────────────────────────────────
        footer = tk.Frame(card, bg="#0f172a")
        footer.pack(fill="x", padx=0, pady=0)
        tk.Label(footer, text="  Click to close  ·  ESC  ·  auto-closes in 30s  ",
                 font=("Segoe UI", 8), fg="#475569", bg="#0f172a",
                 anchor="e").pack(fill="x", padx=14, pady=6)

        # ── Position: center screen ────────────────────────────────────
        popup.update_idletasks()
        sw = popup.winfo_screenwidth()
        sh = popup.winfo_screenheight()
        pw = min(popup.winfo_reqwidth(), W + 40)
        ph = min(popup.winfo_reqheight(), MAX_H)
        popup.geometry(f"{pw}x{ph}+{(sw - pw) // 2}+{(sh - ph) // 2}")

        # ── Fade-in animation ──────────────────────────────────────────
        def _fade_in(step=0):
            if step <= 10:
                try:
                    popup.attributes("-alpha", step / 10 * 0.97)
                    popup.after(20, lambda: _fade_in(step + 1))
                except: pass
        _fade_in()

        # ── Auto-close after 30s ───────────────────────────────────────
        def _close():
            try:
                def _fade_out(step=10):
                    if step >= 0:
                        try:
                            popup.attributes("-alpha", step / 10 * 0.97)
                            popup.after(30, lambda: _fade_out(step - 1))
                        except: pass
                    else:
                        try: popup.destroy()
                        except: pass
                _fade_out()
            except: pass

        self._grammar_close_id = popup.after(30000, _close)

        # ── Hover: pause / resume auto-close ──────────────────────────
        def _on_enter(e):
            try: popup.after_cancel(self._grammar_close_id)
            except: pass
        def _on_leave(e):
            try: popup.after_cancel(self._grammar_close_id)
            except: pass
            self._grammar_close_id = popup.after(30000, _close)

        def _bind_hover(w):
            w.bind("<Enter>", _on_enter)
            w.bind("<Leave>", _on_leave)
            for ch in w.winfo_children(): _bind_hover(ch)
        _bind_hover(popup)

        # ── Click to close ─────────────────────────────────────────────
        def _on_click(e):
            # Don't close if clicking scrollbar or selecting text
            if isinstance(e.widget, tk.Scrollbar): return
            try: popup.after_cancel(self._grammar_close_id)
            except: pass
            _close()

        def _bind_all_click(w):
            if not isinstance(w, (tk.Scrollbar, tk.Text)):
                w.bind("<Button-1>", _on_click)
            for ch in w.winfo_children(): _bind_all_click(ch)
        _bind_all_click(popup)

        # ── ESC to close ───────────────────────────────────────────────
        popup.bind("<Escape>", lambda e: _close())
        popup.focus_set()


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
            self.status_label.config(text="Ready • Ctrl+Shift+Q (Dictionary) / Alt+Shift+W (Grammar)")
        except:
            pass

# ---------------------------------------------------------------------------
# SQLite / Wiktionary offline dictionary
# ---------------------------------------------------------------------------
DB_PATH = os.path.expanduser("~/.local/share/dict-data/wiktionary.db")

def get_vietnamese_meaning(word):
    """
    Call AI to get a short Vietnamese translation for *word*.
    Handles inflected forms (past tense, plural, comparative, etc.) correctly.
    Returns a single short string, e.g. "thu hoạch (quá khứ: thu hoạch)".
    """
    global current_key_idx
    prompt = f"""Dịch "{word}" sang tiếng Việt.
Nếu là dạng chia/biến thể, ghi rõ từ gốc.
Trả lời ngắn: [nghĩa] (từ gốc: [base] nếu có).
VD: harvested → "thu hoạch (từ gốc: harvest)"
Không giải thích thêm."""
    for _ in range(len(API_KEYS)):
        try:
            client = genai.Client(api_key=API_KEYS[current_key_idx])
            response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
            return response.text.strip()
        except errors.APIError as e:
            if e.code == 429:
                current_key_idx = (current_key_idx + 1) % len(API_KEYS)
            else:
                return ""
        except Exception:
            return ""
    return ""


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
            "SELECT part_of_speech, definition, definition_vi, examples, ipa "
            "FROM words WHERE word LIKE ? LIMIT 10",
            (word,)
        )
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            return None

        # Stub patterns: Wiktionary often stores "plural of X", "past tense of X" etc.
        STUB_PATTERNS = re.compile(
            r'^(plural|singular|past tense|past participle|present participle|'
            r'third.person|comparative|superlative|inflection|form|alternative|'
            r'misspelling|obsolete form|simple past)\b',
            re.IGNORECASE
        )

        lines = [f"Word: {word}"]
        ipa_added = False
        found_good_def = False
        for pos, definition, definition_vi, examples, ipa in rows:
            if ipa and not ipa_added:
                ipa_match = re.search(r'/[^/]+/', ipa)
                if ipa_match:
                    lines.append(f"IPA: {ipa_match.group(0)}")
                    ipa_added = True

            # Strip Wiktionary wiki-markup (safety pass; setup_dictionary already cleans)
            clean_def = re.sub(r'\{\{[^}]*\}\}', '', definition)
            clean_def = re.sub(r'\[\[([^\]|]*\|)?([^\]]*)\]\]', r'\2', clean_def)
            clean_def = re.sub(r'[{}]', '', clean_def).strip()

            if not clean_def or len(clean_def) < 5:
                continue

            # Skip stub/inflection definitions — fall through to next row or AI
            first_line = clean_def.split("\n")[0]
            if STUB_PATTERNS.match(first_line):
                continue

            lines.append(f"Part of Speech: {pos}")

            # Vietnamese: prefer stored definition_vi; fall back to live lookup
            viet = (definition_vi or "").strip() or get_vietnamese_meaning(word)
            if viet:
                lines.append(f"Vietnamese: {viet}")

            # Clean definition: strip leading number bullets and bracket labels
            clean_def = re.sub(r'^\d+\.\s*', '', clean_def)
            clean_def = re.sub(r'^\[[^\]]{1,40}\]\s*', '', clean_def)
            clean_def = re.sub(r'\([^)]{1,30}obsolete[^)]*\)\s*', '', clean_def, flags=re.IGNORECASE)
            clean_def = re.split(r'(?<=[.!?])\s+|\n', clean_def)[0].strip()
            lines.append(f"Definition: {clean_def}")

            # Show only first example sentence
            if examples and examples.strip():
                first_ex = ""
                for line in examples.strip().splitlines():
                    line = line.lstrip('•-* ').strip()
                    if line:
                        first_ex = line
                        break
                if first_ex:
                    lines.append(f"Example: {first_ex[:150]}")

            found_good_def = True
            break  # only first valid definition

        # If all DB definitions were stubs, let AI handle it
        if not found_good_def:
            return None

        return "\n".join(lines)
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
    prompt = f"""Provide a dictionary entry for "{word}". Use this EXACT format and nothing else:

Word: {word}
IPA: /pronunciation/
Part of Speech: noun/verb/adj/etc
Vietnamese: nghĩa tiếng Việt ngắn gọn (3-6 từ)
Definition: one clear, modern English definition (1 sentence, no brackets or labels)
Example: one short example sentence using the word

Rules: no markdown, no extra text, no numbered lists, no (obsolete) labels."""
    for _ in range(len(API_KEYS)):
        try:
            client = genai.Client(api_key=API_KEYS[current_key_idx])
            response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
            result = response.text.strip()
            # Remove markdown code blocks if present
            result = result.replace('```', '').replace('markdown', '').strip()
            return result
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
Analyze this English sentence's grammar. Use color tags: <green>(+)(-)(?))</green>, <red>core grammar</red>, <b>key terms</b>.

Respond in this EXACT format:

--- GRAMMAR STRUCTURE ---
Name: <b>[Structure name]</b>

<green>(+)</green> S + <red>[verb form]</red> + O → Example: [sentence]
<green>(-)</green> S + <red>[neg form]</red> + V + O → Example: [sentence]
<green>(?)</green> <red>[aux]</red> + S + V? → Example: [sentence]

Diagram: [S + <red>grammar</red> + O using symbols]

--- SENTENCE ANALYSIS ---
• <b>"[words]"</b> → [grammatical function]

--- TRANSLATE SENTENCE ---
[Vietnamese translation]

--- USAGE ---
[When to use this structure]

--- VOCABULARY ---
• <b>[word]</b> (POS): [definition]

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

def grab_clipboard_text(hwnd=None):
    """Grab selected text: restore focus to original window, then Ctrl+C via SendInput."""
    import ctypes
    import ctypes.wintypes
    
    user32 = ctypes.windll.user32
    
    # --- SendInput structures ---
    INPUT_KEYBOARD = 1
    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_SCANCODE = 0x0008
    
    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", ctypes.c_ushort),
            ("wScan", ctypes.c_ushort),
            ("dwFlags", ctypes.c_ulong),
            ("time", ctypes.c_ulong),
            ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
        ]
    
    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [("uMsg", ctypes.c_ulong), ("wParamL", ctypes.c_ushort), ("wParamH", ctypes.c_ushort)]
    
    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", ctypes.c_ulong),
                     ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]
    
    class INPUT_UNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]
    
    class INPUT(ctypes.Structure):
        _fields_ = [("type", ctypes.c_ulong), ("union", INPUT_UNION)]
    
    def make_input(vk, flags=0):
        inp = INPUT()
        inp.type = INPUT_KEYBOARD
        inp.union.ki.wVk = vk
        inp.union.ki.dwFlags = flags
        return inp
    
    # --- Key codes ---
    VK_MENU = 0x12      # Alt
    VK_LMENU = 0xA4     # Left Alt
    VK_RMENU = 0xA5     # Right Alt
    VK_CONTROL = 0x11
    VK_LCONTROL = 0xA2
    VK_SHIFT = 0x10
    VK_LWIN = 0x5B
    VK_C = 0x43
    
    # 1. Lưu cửa sổ gốc
    if hwnd is None:
        hwnd = user32.GetForegroundWindow()
    
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    print(f"DEBUG: Target window: '{buf.value}' (hwnd={hwnd})")
    
    # 2. Chờ cho đến khi TẤT CẢ modifier keys (VẬT LÝ) được nhả hoàn toàn
    VK_LCONTROL = 0xA2
    VK_RCONTROL = 0xA3
    VK_LSHIFT = 0xA0
    VK_RSHIFT = 0xA1
    print("DEBUG: Waiting for modifier keys physical release...")
    for i in range(30):  # max 3 giây
        ctrl_held = (user32.GetAsyncKeyState(VK_CONTROL) & 0x8000) or \
                    (user32.GetAsyncKeyState(VK_LCONTROL) & 0x8000) or \
                    (user32.GetAsyncKeyState(VK_RCONTROL) & 0x8000)
        shift_held = (user32.GetAsyncKeyState(VK_SHIFT) & 0x8000) or \
                     (user32.GetAsyncKeyState(VK_LSHIFT) & 0x8000) or \
                     (user32.GetAsyncKeyState(VK_RSHIFT) & 0x8000)
        alt_held = (user32.GetAsyncKeyState(VK_MENU) & 0x8000)
        if not (ctrl_held or shift_held or alt_held):
            print(f"DEBUG: All modifiers released after {i*100}ms")
            break
        time.sleep(0.1)
    else:
        print("DEBUG: Some modifiers still held after 3s, proceeding anyway")
    
    time.sleep(0.1)  # buffer nhỏ sau khi nhả
    
    # 3. Đưa focus về cửa sổ gốc
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.15)
    
    # 4. Force-release TẤT CẢ modifier keys bằng SendInput (phòng hờ)
    release_mods = (INPUT * 6)(
        make_input(VK_MENU, KEYEVENTF_KEYUP),
        make_input(VK_LMENU, KEYEVENTF_KEYUP),
        make_input(VK_RMENU, KEYEVENTF_KEYUP),
        make_input(VK_SHIFT, KEYEVENTF_KEYUP),
        make_input(VK_LWIN, KEYEVENTF_KEYUP),
        make_input(VK_CONTROL, KEYEVENTF_KEYUP),
    )
    user32.SendInput(6, ctypes.byref(release_mods), ctypes.sizeof(INPUT))
    time.sleep(0.1)
    
    # 5. Xóa clipboard
    pyperclip.copy('')
    time.sleep(0.05)
    
    # 6. Gửi Ctrl+C bằng SendInput
    ctrl_c = (INPUT * 4)(
        make_input(VK_CONTROL),            # Ctrl down
        make_input(VK_C),                  # C down
        make_input(VK_C, KEYEVENTF_KEYUP), # C up
        make_input(VK_CONTROL, KEYEVENTF_KEYUP),  # Ctrl up
    )
    result = user32.SendInput(4, ctypes.byref(ctrl_c), ctypes.sizeof(INPUT))
    print(f"DEBUG: SendInput returned {result} (expected 4)")
    time.sleep(0.4)
    
    # 7. Đọc clipboard
    text = pyperclip.paste().strip()
    if not text:
        time.sleep(0.3)
        text = pyperclip.paste().strip()
    print(f"DEBUG grab_clipboard_text: '{text}'")
    return text

def process_dictionary_hotkey(gui):
    """Ctrl+Shift+Q: DB-first lookup (falls back to AI if not in DB)."""
    print("\n--- Dictionary Hotkey (DB-first) Triggered ---")
    import ctypes
    hwnd = ctypes.windll.user32.GetForegroundWindow()

    global last_hotkey_time
    if time.time() - last_hotkey_time < 0.5: return
    last_hotkey_time = time.time()

    target_word = grab_clipboard_text(hwnd)
    if not target_word:
        gui.show_result("Error", "No text selected!\n\nPlease select a word and press the hotkey again.")
        return

    words = re.findall(r'\b[a-zA-Z]+\b', target_word)
    if not words:
        return gui.show_result("Error", "No valid English word found.")

    target_word = words[0]
    print(f"DEBUG: Looking up word (DB-first): '{target_word}'")
    gui.show_result("Looking up...", f'"{target_word}"')
    def _do_lookup():
        try:
            result = lookup_word(target_word)   # DB first, then AI
            gui.show_result("AI Dictionary", result)
        except Exception as e:
            gui.show_result("Dictionary Error", f"Lookup failed: {str(e)}")
    threading.Thread(target=_do_lookup, daemon=True).start()


def process_ai_dictionary_hotkey(gui):
    """Ctrl+M: AI API lookup only — skips local DB entirely."""
    print("\n--- AI Dictionary Hotkey (API-only) Triggered ---")
    import ctypes
    hwnd = ctypes.windll.user32.GetForegroundWindow()

    global last_hotkey_time
    if time.time() - last_hotkey_time < 0.5: return
    last_hotkey_time = time.time()

    target_word = grab_clipboard_text(hwnd)
    if not target_word:
        gui.show_result("Error", "No text selected!\n\nPlease select a word and press Ctrl+M again.")
        return

    words = re.findall(r'\b[a-zA-Z]+\b', target_word)
    if not words:
        return gui.show_result("Error", "No valid English word found.")

    target_word = words[0]
    print(f"DEBUG: Looking up word (AI-only): '{target_word}'")
    gui.show_result("Looking up...", f'"{target_word}"  ✨ AI')
    def _do_lookup():
        try:
            result = lookup_word_with_ai(target_word)   # AI only, no DB
            gui.show_result("AI Dictionary", result)
        except Exception as e:
            gui.show_result("Dictionary Error", f"Lookup failed: {str(e)}")
    threading.Thread(target=_do_lookup, daemon=True).start()

def process_grammar_hotkey(gui):
    import ctypes
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    
    global last_hotkey_time
    if time.time() - last_hotkey_time < 1.0: return
    last_hotkey_time = time.time()

    text = grab_clipboard_text(hwnd)
    if not text:
        return gui.show_result("Error", "No text selected!")
    gui.show_result("Analyzing...", f"⚙️  Analyzing grammar...")
    threading.Thread(target=lambda: gui.show_result("Structure Analysis", analyze_structure_with_ai(text)), daemon=True).start()

def start_listener(gui):
    """Listen for Ctrl+Shift+Q (dictionary) and Ctrl+Shift+W (grammar) using pynput."""
    ctrl_pressed = False
    shift_pressed = False
    alt_pressed = False
    
    print("\n[Hotkey] Setting up pynput listener (Ctrl+Shift+Q / Alt+Shift+W)...")
    
    def on_press(key):
        nonlocal ctrl_pressed, shift_pressed, alt_pressed
        try:
            if key in (pynput_keyboard.Key.ctrl, pynput_keyboard.Key.ctrl_l, pynput_keyboard.Key.ctrl_r):
                ctrl_pressed = True
            elif key in (pynput_keyboard.Key.shift, pynput_keyboard.Key.shift_l, pynput_keyboard.Key.shift_r):
                shift_pressed = True
            elif key in (pynput_keyboard.Key.alt, pynput_keyboard.Key.alt_l, pynput_keyboard.Key.alt_r):
                alt_pressed = True
            elif key == pynput_keyboard.Key.f12:
                print("[Hotkey] F12 → Quitting app...")
                try: gui.root.after(0, gui.root.destroy)
                except: pass
                import os; os._exit(0)
        except AttributeError:
            pass
    
    def on_release(key):
        nonlocal ctrl_pressed, shift_pressed, alt_pressed
        try:
            if key in (pynput_keyboard.Key.ctrl, pynput_keyboard.Key.ctrl_l, pynput_keyboard.Key.ctrl_r):
                ctrl_pressed = False
            elif key in (pynput_keyboard.Key.shift, pynput_keyboard.Key.shift_l, pynput_keyboard.Key.shift_r):
                shift_pressed = False
            elif key in (pynput_keyboard.Key.alt, pynput_keyboard.Key.alt_l, pynput_keyboard.Key.alt_r):
                alt_pressed = False
            elif hasattr(key, 'char') and key.char is not None:
                char = key.char.lower() if key.char else ''
                vk = getattr(key, 'vk', 0)
                # Ctrl+Shift+Q → Dictionary
                if (char == 'q' or vk == 81) and ctrl_pressed and shift_pressed:
                    print("[Hotkey] Ctrl+Shift+Q triggered!")
                    threading.Thread(target=lambda: process_dictionary_hotkey(gui), daemon=True).start()
                # Alt+Shift+W → Grammar
                elif (char == 'w' or vk == 87) and alt_pressed and shift_pressed:
                    print("[Hotkey] Alt+Shift+W triggered!")
                    threading.Thread(target=lambda: process_grammar_hotkey(gui), daemon=True).start()
                # Ctrl+M → AI-only dictionary
                elif (char == 'm' or vk == 77) and ctrl_pressed and not shift_pressed and not alt_pressed:
                    print("[Hotkey] Ctrl+M triggered!")
                    threading.Thread(target=lambda: process_ai_dictionary_hotkey(gui), daemon=True).start()
            elif hasattr(key, 'vk'):
                # Fallback for when char is None but vk is set
                if key.vk == 81 and ctrl_pressed and shift_pressed:  # Q
                    print("[Hotkey] Ctrl+Shift+Q triggered!")
                    threading.Thread(target=lambda: process_dictionary_hotkey(gui), daemon=True).start()
                elif key.vk == 87 and alt_pressed and shift_pressed:  # W
                    print("[Hotkey] Alt+Shift+W triggered!")
                    threading.Thread(target=lambda: process_grammar_hotkey(gui), daemon=True).start()
                elif key.vk == 77 and ctrl_pressed and not shift_pressed and not alt_pressed:  # M
                    print("[Hotkey] Ctrl+M triggered!")
                    threading.Thread(target=lambda: process_ai_dictionary_hotkey(gui), daemon=True).start()
        except AttributeError:
            pass
    
    pynput_listener = pynput_keyboard.Listener(on_press=on_press, on_release=on_release)
    pynput_listener.start()
    print("[Hotkey] Pynput listener ready!")
    
    print("\n[Listener] Hotkey listener is running...")
    print("[Listener] Press Ctrl+C in terminal to stop.\n")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    print("Activating AI Linguist...")
    print("Hotkeys:")
    print("  Ctrl+Shift+Q   : Dictionary lookup (DB → AI fallback)")
    print("  Ctrl+M         : Dictionary lookup (AI API only)")
    print("  Alt+Shift+W    : Grammar Analysis")
    print("  F12            : Quit app")
    print("  ESC            : Hide window")

    gui = ModernLinguistGUI()
    gui.root.after(500, gui.root.deiconify)

    threading.Thread(target=start_listener, args=(gui,), daemon=True).start()
    gui.root.mainloop()