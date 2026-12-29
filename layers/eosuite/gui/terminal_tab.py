# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
EoSuite Terminal Tab — Embedded terminal using subprocess.
"""
import codecs
import os
import sys
import subprocess
import threading
import re
import tkinter as tk
from tkinter import ttk, scrolledtext


class TerminalTab(ttk.Frame):
    """Embedded terminal tab that runs a shell process."""

    ANSI_COLORS = {
        "30": "#000000", "31": "#cc0000", "32": "#4e9a06",
        "33": "#c4a000", "34": "#3465a4", "35": "#75507b",
        "36": "#06989a", "37": "#d3d7cf",
        "90": "#555753", "91": "#ef2929", "92": "#8ae234",
        "93": "#fce94f", "94": "#729fcf", "95": "#ad7fa8",
        "96": "#34e2e2", "97": "#eeeeec",
    }

    # A complete CSI sequence. Only the "m" ones (colour, bold) change the text;
    # the others move a cursor this widget does not have and are dropped.
    ANSI_RE = re.compile(r"\x1b\[([0-9;?]*)([@-~])")
    # The start of a sequence whose end has not arrived yet.
    ANSI_PARTIAL_RE = re.compile(r"\x1b(?:\[[0-9;?]*)?\Z")

    def __init__(self, parent, app, command=None):
        super().__init__(parent)
        self.app = app
        self.process = None
        self._running = False
        self._ansi_partial = ""
        self._ansi_color = None
        self._ansi_bold = False
        self._build()
        self._start_process(command)

    def _build(self):
        c = self.app.theme.colors

        self.output = scrolledtext.ScrolledText(
            self,
            bg=c["terminal_bg"],
            fg=c["terminal_fg"],
            insertbackground=c["terminal_fg"],
            font=("Consolas", 11),
            wrap=tk.WORD,
            state=tk.NORMAL,
            relief=tk.FLAT,
            borderwidth=0,
            padx=6,
            pady=4,
        )
        self.output.pack(fill=tk.BOTH, expand=True)

        for code, color in self.ANSI_COLORS.items():
            self.output.tag_configure(f"ansi_{code}", foreground=color)
        self.output.tag_configure("bold", font=("Consolas", 11, "bold"))

        input_frame = ttk.Frame(self)
        input_frame.pack(fill=tk.X)

        ttk.Label(input_frame, text=" ❯ ",
                  font=("Consolas", 11, "bold")).pack(side=tk.LEFT)

        self.input_var = tk.StringVar()
        self.input_entry = ttk.Entry(
            input_frame, textvariable=self.input_var,
            font=("Consolas", 11))
        self.input_entry.pack(fill=tk.X, expand=True, side=tk.LEFT, padx=(0, 4))
        self.input_entry.bind("<Return>", self._on_enter)
        self.input_entry.bind("<Up>", self._on_history_up)
        self.input_entry.bind("<Down>", self._on_history_down)
        self.input_entry.focus_set()

        self._history = []
        self._history_idx = -1

    def _start_process(self, command=None):
        if command:
            self._spawn(command, shell=True)
        else:
            if sys.platform == "win32":
                self._spawn("cmd.exe", shell=False)
            else:
                shell = os.environ.get("SHELL", "/bin/bash")
                self._spawn(shell, shell=False)

    def _spawn(self, cmd, shell=False):
        try:
            creation_flags = 0
            if sys.platform == "win32":
                creation_flags = subprocess.CREATE_NO_WINDOW

            if shell:
                self.process = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    shell=True,
                    bufsize=0,
                    creationflags=creation_flags,
                )
            else:
                self.process = subprocess.Popen(
                    [cmd] if isinstance(cmd, str) else cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    bufsize=0,
                    creationflags=creation_flags,
                )
            self._running = True
            t = threading.Thread(target=self._read_output, daemon=True)
            t.start()
        except Exception as e:
            self._append_text(f"[Error starting process: {e}]\n")

    def _read_output(self):
        # The pipe is unbuffered, so read() returns what is there. A character
        # can be cut in two between reads; the decoder keeps the first half.
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        try:
            while True:
                data = self.process.stdout.read(4096)
                text = decoder.decode(data, final=not data)
                if text:
                    self.after(0, self._append_text, text)
                if not data:
                    break
            self.process.wait()
            self.after(0, self._append_text, "\n[Process exited]\n")
        except Exception:
            pass

    def _set_ansi_style(self, params: str):
        for code in params.split(";"):
            code = code.lstrip("0")
            if code == "":
                self._ansi_color = None
                self._ansi_bold = False
            elif code == "1":
                self._ansi_bold = True
            elif code == "22":
                self._ansi_bold = False
            elif code == "39":
                self._ansi_color = None
            elif code in self.ANSI_COLORS:
                self._ansi_color = f"ansi_{code}"
            elif code in ("38", "48"):
                # 256-colour and RGB values follow; they are not codes.
                break

    def _insert_styled(self, text: str):
        if not text:
            return
        tags = []
        if self._ansi_color:
            tags.append(self._ansi_color)
        if self._ansi_bold:
            tags.append("bold")
        self.output.insert(tk.END, text, tuple(tags))

    def _append_text(self, text: str):
        text = self._ansi_partial + text
        self._ansi_partial = ""
        partial = self.ANSI_PARTIAL_RE.search(text)
        if partial:
            self._ansi_partial = partial.group()
            text = text[:partial.start()]

        self.output.config(state=tk.NORMAL)
        pos = 0
        for match in self.ANSI_RE.finditer(text):
            self._insert_styled(text[pos:match.start()])
            pos = match.end()
            if match.group(2) == "m":
                self._set_ansi_style(match.group(1))
        self._insert_styled(text[pos:])
        self.output.see(tk.END)

    def _on_enter(self, _event):
        cmd = self.input_var.get()
        self.input_var.set("")
        if cmd.strip():
            self._history.append(cmd)
            self._history_idx = len(self._history)
        if self.process and self.process.poll() is None:
            try:
                self.process.stdin.write((cmd + "\n").encode("utf-8"))
                self.process.stdin.flush()
            except Exception as e:
                self._append_text(f"[Send error: {e}]\n")

    def _on_history_up(self, _event):
        if self._history and self._history_idx > 0:
            self._history_idx -= 1
            self.input_var.set(self._history[self._history_idx])

    def _on_history_down(self, _event):
        if self._history_idx < len(self._history) - 1:
            self._history_idx += 1
            self.input_var.set(self._history[self._history_idx])
        else:
            self._history_idx = len(self._history)
            self.input_var.set("")

    def on_close(self):
        self._running = False
        if self.process and self.process.poll() is None:
            try:
                self.process.terminate()
            except Exception:
                pass
