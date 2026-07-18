import os
import sys
import ctypes
import subprocess

# Prevent CMD window from flashing/opening
if sys.executable.endswith("python.exe") and "--debug" not in sys.argv:
    pythonw_path = sys.executable.replace("python.exe", "pythonw.exe")
    if os.path.exists(pythonw_path):
        subprocess.Popen([pythonw_path] + sys.argv, creationflags=0x08000000)
        sys.exit(0)

# Fallback: Hide console window immediately if it is still visible
hwnd = ctypes.windll.kernel32.GetConsoleWindow()
if hwnd:
    ctypes.windll.user32.ShowWindow(hwnd, 0) # SW_HIDE = 0

import threading
import time
import tempfile
from math import gcd

# Try to enable High DPI Awareness to prevent pixelation/blurriness
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2) # PROCESS_PER_MONITOR_DPI_AWARE
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import tkinter as tk
import tkinter.messagebox as messagebox

# ==============================================================================
# WIN32 API DECLARATIONS
# ==============================================================================

class DEVMODE(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName",        ctypes.c_char * 32),
        ("dmSpecVersion",       ctypes.c_ushort),
        ("dmDriverVersion",     ctypes.c_ushort),
        ("dmSize",              ctypes.c_ushort),
        ("dmDriverExtra",       ctypes.c_ushort),
        ("dmFields",            ctypes.c_ulong),
        ("dmPositionX",         ctypes.c_long),
        ("dmPositionY",         ctypes.c_long),
        ("dmDisplayOrientation",ctypes.c_ulong),
        ("dmDisplayFixedOutput",ctypes.c_ulong),
        ("dmColor",             ctypes.c_short),
        ("dmDuplex",            ctypes.c_short),
        ("dmYResolution",       ctypes.c_short),
        ("dmTTOption",          ctypes.c_short),
        ("dmCollate",           ctypes.c_short),
        ("dmFormName",          ctypes.c_char * 32),
        ("dmLogPixels",         ctypes.c_ushort),
        ("dmBitsPerPel",        ctypes.c_ulong),
        ("dmPelsWidth",         ctypes.c_ulong),
        ("dmPelsHeight",        ctypes.c_ulong),
        ("dmDisplayFlags",      ctypes.c_ulong),
        ("dmDisplayFrequency",  ctypes.c_ulong),
        ("dmICMMethod",         ctypes.c_ulong),
        ("dmICMIntent",         ctypes.c_ulong),
        ("dmMediaType",         ctypes.c_ulong),
        ("dmDitherType",        ctypes.c_ulong),
        ("dmReserved1",         ctypes.c_ulong),
        ("dmReserved2",         ctypes.c_ulong),
        ("dmPanningWidth",      ctypes.c_ulong),
        ("dmPanningHeight",     ctypes.c_ulong),
    ]

ENUM_CURRENT_SETTINGS  = -1
DM_PELSWIDTH           = 0x00080000
DM_PELSHEIGHT          = 0x00100000
DM_DISPLAYFREQUENCY    = 0x00400000
DM_DISPLAYFIXEDOUTPUT  = 0x20000000
DMDFO_STRETCH          = 1

user32 = ctypes.windll.user32

def get_current_display_settings():
    dm = DEVMODE()
    dm.dmSize = ctypes.sizeof(DEVMODE)
    if user32.EnumDisplaySettingsA(None, ENUM_CURRENT_SETTINGS, ctypes.byref(dm)):
        return {
            "width":     int(dm.dmPelsWidth),
            "height":    int(dm.dmPelsHeight),
            "frequency": int(dm.dmDisplayFrequency),
            "bits":      int(dm.dmBitsPerPel),
        }
    return None

def change_display_resolution(width, height, original_frequency=None):
    dm = DEVMODE()
    dm.dmSize = ctypes.sizeof(DEVMODE)
    if user32.EnumDisplaySettingsA(None, ENUM_CURRENT_SETTINGS, ctypes.byref(dm)):
        dm.dmPelsWidth          = width
        dm.dmPelsHeight         = height
        dm.dmFields             = DM_PELSWIDTH | DM_PELSHEIGHT | DM_DISPLAYFIXEDOUTPUT
        dm.dmDisplayFixedOutput = DMDFO_STRETCH
        if original_frequency and original_frequency > 0:
            dm.dmDisplayFrequency = original_frequency
            dm.dmFields |= DM_DISPLAYFREQUENCY
        return user32.ChangeDisplaySettingsA(ctypes.byref(dm), 0)
    return -9

def scan_all_resolutions():
    seen, result = set(), []
    dm = DEVMODE()
    dm.dmSize = ctypes.sizeof(DEVMODE)
    i = 0
    while user32.EnumDisplaySettingsA(None, i, ctypes.byref(dm)):
        key = (int(dm.dmPelsWidth), int(dm.dmPelsHeight))
        if key not in seen:
            seen.add(key)
            result.append(key)
        i += 1
    return result

def get_aspect_label(w, h):
    ratio = w / h
    for r, label in [
        (1.0,   "1:1"),
        (4/3,   "4:3"),
        (5/4,   "5:4"),
        (3/2,   "3:2"),
        (16/10, "16:10"),
        (16/9,  "16:9"),
    ]:
        if abs(ratio - r) < 0.035:
            return label
    g = gcd(w, h)
    return f"{w//g}:{h//g}"

def get_basik_resolutions(native_w, native_h, all_res):
    BASIK = [1.0, 4/3, 5/4, 3/2]
    out = []
    for w, h in all_res:
        if w >= native_w or h > native_h:
            continue
        ratio = w / h
        if any(abs(ratio - r) < 0.04 for r in BASIK):
            out.append((w, h, get_aspect_label(w, h)))
    out.sort(key=lambda x: -x[0])
    return out

# ==============================================================================
# PHONETIC TURKISH SPEECH (TTS)
# ==============================================================================

def speak_async(action):
    """
    Speaks confirmation text. Uses native Turkish voice if available.
    If only English voice is available, uses custom phonetic styling so it
    pronounces 'Açıldı' / 'Kapandı' cleanly in Turkish.
    """
    try:
        vbs_content = f'''
        Set Sapi = CreateObject("SAPI.SpVoice")
        Dim targetVoice
        Set targetVoice = Nothing

        ' Attempt to get Turkish voice (Language ID 41f)
        On Error Resume Next
        Set trVoices = Sapi.GetVoices("Language=41f")
        If trVoices.Count > 0 Then
            Set targetVoice = trVoices.Item(0)
        End If
        On Error GoTo 0

        ' Fallback to standard Female voice (Zira, Hazel, Helena, etc.)
        If targetVoice Is Nothing Then
            For Each Voice In Sapi.GetVoices
                desc = LCase(Voice.GetDescription)
                If InStr(desc, "female") > 0 Or InStr(desc, "zira") > 0 Or InStr(desc, "hazel") > 0 Then
                    Set targetVoice = Voice
                    Exit For
                End If
            Next
        End If

        If Not targetVoice Is Nothing Then
            Set Sapi.Voice = targetVoice
        End If

        Dim descVoice, textToSpeak
        descVoice = LCase(Sapi.Voice.GetDescription)

        ' If genuine Turkish voice, speak standard Turkish
        If InStr(descVoice, "turkish") > 0 Or InStr(descVoice, "türkçe") > 0 Or InStr(descVoice, "tr-tr") > 0 Then
            If "{action}" = "on" Then
                textToSpeak = "Açıldı"
            Else
                textToSpeak = "Kapandı"
            End If
        Else
            ' English voice speaking phonetic Turkish to sound native
            If "{action}" = "on" Then
                textToSpeak = "Ah chull duh"
            Else
                textToSpeak = "Kah pawn duh"
            End If
        End If

        Sapi.Speak textToSpeak
        '''
        temp_dir = tempfile.gettempdir()
        vbs_path = os.path.join(temp_dir, "speak.vbs")
        with open(vbs_path, "w", encoding="ansi") as f:
            f.write(vbs_content)
        subprocess.Popen(["wscript.exe", vbs_path], creationflags=0x08000000)
    except Exception as e:
        print("TTS Error:", e)

# ==============================================================================
# SPRING DYNAMICS
# ==============================================================================

class Spring:
    def __init__(self, value=0.0, stiffness=450.0, damping=26.0, mass=0.8):
        self.value     = float(value)
        self.velocity  = 0.0
        self.target    = float(value)
        self.stiffness = stiffness
        self.damping   = damping
        self.mass      = mass

    def target_to(self, t, initial_velocity=0.0):
        self.target    = float(t)
        self.velocity += initial_velocity

    def step(self, dt=0.016):
        Fs = -self.stiffness * (self.value - self.target)
        Fd = -self.damping   *  self.velocity
        a  = (Fs + Fd) / self.mass
        self.velocity += a  * dt
        self.value    += self.velocity * dt
        if abs(self.value - self.target) < 0.001 and abs(self.velocity) < 0.005:
            self.value    = self.target
            self.velocity = 0.0
            return True
        return False

# ==============================================================================
# DRAWING UTILS
# ==============================================================================

def draw_rounded_rect(canvas, x1, y1, x2, y2, radius, **kwargs):
    points = [
        x1 + radius, y1,
        x1 + radius, y1,
        x2 - radius, y1,
        x2 - radius, y1,
        x2, y1,
        x2, y1 + radius,
        x2, y1 + radius,
        x2, y2 - radius,
        x2, y2 - radius,
        x2, y2,
        x2 - radius, y2,
        x2 - radius, y2,
        x1 + radius, y2,
        x1 + radius, y2,
        x1, y2,
        x1, y2 - radius,
        x1, y2 - radius,
        x1, y1 + radius,
        x1, y1 + radius,
        x1, y1
    ]
    return canvas.create_polygon(points, **kwargs, smooth=True)

# ==============================================================================
# IOS TOGGLE SWITCH
# ==============================================================================

class ToggleSwitch(tk.Canvas):
    W, H, PAD = 88, 48, 3
    OFF = (24, 24, 35)
    ON  = (0, 242, 254)

    def __init__(self, parent, on=False, command=None, **kw):
        super().__init__(parent, width=self.W, height=self.H,
                         bd=0, highlightthickness=0, cursor="hand2", **kw)
        self.on      = on
        self.command = command
        init         = 1.0 if on else 0.0

        self.pos_s = Spring(init, stiffness=580, damping=28, mass=0.7)
        self.col_s = Spring(init, stiffness=350, damping=24, mass=1.0)
        self._job  = None

        self.bind("<Button-1>", self._click)
        self._draw()

    def set_state(self, on, animate=True):
        self.on = on
        t = 1.0 if on else 0.0
        if animate:
            self.pos_s.target_to(t)
            self.col_s.target_to(t)
            self._kick()
        else:
            self.pos_s.value = self.pos_s.target = t
            self.col_s.value = self.col_s.target = t
            self.pos_s.velocity = self.col_s.velocity = 0.0
            self._draw()

    def _click(self, _):
        self.on = not self.on
        flick = 0.9 if self.on else -0.9
        self.pos_s.target_to(1.0 if self.on else 0.0, flick)
        self.col_s.target_to(1.0 if self.on else 0.0)
        self._kick()
        if self.command:
            self.command(self.on)

    @staticmethod
    def _lerp(a, b, t):
        t = max(0.0, min(1.0, t))
        return int(a + (b - a) * t)

    def _draw(self):
        self.delete("all")
        W, H, P = self.W, self.H, self.PAD
        t  = max(0.0, min(1.0, self.col_s.value))
        r  = self._lerp(self.OFF[0], self.ON[0], t)
        g  = self._lerp(self.OFF[1], self.ON[1], t)
        b  = self._lerp(self.OFF[2], self.ON[2], t)
        tc = f"#{r:02x}{g:02x}{b:02x}"

        draw_rounded_rect(self, P, P, W-P, H-P, radius=(H-2*P)//2, fill=tc, outline="")

        hh = H - 2 * P
        pt   = max(0.0, min(1.0, self.pos_s.value))
        xmin = P + hh // 2 + 1
        xmax = W - P - hh // 2 - 1
        cx   = xmin + (xmax - xmin) * pt
        tr   = hh // 2 - 3

        self.create_oval(cx-tr+1, P+3, cx+tr+1, H-P+1, fill="#04040A", outline="")
        self.create_oval(cx-tr, P+1, cx+tr, H-P-1, fill="#FFFFFF", outline="")

    def _kick(self):
        if self._job:
            self.after_cancel(self._job)
        self._step()

    def _step(self):
        s1 = self.pos_s.step(0.016)
        s2 = self.col_s.step(0.016)
        self._draw()
        if not (s1 and s2):
            self._job = self.after(16, self._step)
        else:
            self._job = None


# ==============================================================================
# PREMIUM CANVAS CARD WITH SELECT INDICATOR
# ==============================================================================

ASPECT_PALETTE = {
    "4:3":   "#FF8C42",
    "1:1":   "#A855F7",
    "5:4":   "#00F2FE",
    "3:2":   "#10B981",
    "16:10": "#F59E0B",
    "16:9":  "#6B7280",
}

class ResCard(tk.Canvas):
    BG_N  = "#0E0E16"
    BG_H  = "#141420"
    BG_S  = "#0A1C2E"
    
    BD_N  = "#1B1B26"
    BD_H  = "#2B2B3D"
    BD_S  = "#00F2FE"

    def __init__(self, parent, rw, rh, aspect, desc="", command=None, **kw):
        super().__init__(parent, width=180, height=92, bd=0, highlightthickness=0, cursor="hand2", **kw)
        self.rw      = rw
        self.rh      = rh
        self.aspect  = aspect
        self.desc    = desc
        self.command = command
        self.sel     = False
        self.hover   = False

        self.bind("<Button-1>", self._click)
        self.bind("<Enter>",    self._enter)
        self.bind("<Leave>",    self._leave)
        
        self.draw()

    def _click(self, _):
        if self.command:
            self.command(self)

    def _enter(self, _):
        self.hover = True
        self.draw()

    def _leave(self, _):
        self.hover = False
        self.draw()

    def select(self, v):
        self.sel = v
        self.draw()

    def draw(self):
        self.delete("all")
        
        if self.sel:
            bg, bd = self.BG_S, self.BD_S
            bd_width = 2
        elif self.hover:
            bg, bd = self.BG_H, self.BD_H
            bd_width = 1.5
        else:
            bg, bd = self.BG_N, self.BD_N
            bd_width = 1

        w = self.winfo_reqwidth()
        h = self.winfo_reqheight()
        
        # Base Card Rect
        draw_rounded_rect(self, 2, 2, w-2, h-2, radius=10, fill=bg, outline=bd, width=bd_width)

        badge_color = ASPECT_PALETTE.get(self.aspect, "#8E9297")
        
        # Text details
        self.create_text(18, 18, text=self.aspect, font=("Segoe UI Semibold", 8), fill=badge_color, anchor="w")
        self.create_text(18, 44, text=f"{self.rw} x {self.rh}", font=("Segoe UI", 14, "bold"), fill="#FFFFFF", anchor="w")
        self.create_text(18, 70, text=self.desc, font=("Segoe UI Semibold", 7), fill="#6E6E85", anchor="w")

        # Dynamic Selection Glow Ring in Top-Right Corner
        if self.sel:
            self.create_oval(w-22, 12, w-10, 24, fill=self.BD_S, outline="")
            self.create_oval(w-19, 15, w-13, 21, fill=self.BG_S, outline="")


# ==============================================================================
# MAIN APPLICATION
# ==============================================================================

DESCS = {
    (1440, 1080): "Net · Önerilen",
    (1280, 1080): "Hafif Basık",
    (1080, 1080): "Ultra Basık · Kare",
    (1280,  960): "Klasik Basık",
    (1280, 1024): "Ekstra Geniş",
    (1024,  768): "Maks FPS",
    ( 960,  720): "Hafif FPS Boost",
    ( 800,  600): "Eski Okul",
    ( 640,  480): "Retro",
}

class App:
    BG      = "#06060B"
    BG_BAR  = "#0C0C14"
    BG_FOOT = "#0A0A10"
    ACCENT  = "#00F2FE"
    DIM     = "#242436"
    TEXT    = "#FFFFFF"
    TSUB    = "#8E9297"
    TDIM    = "#3A3A52"
    BORDER  = "#141422"
    
    WIN_W   = 440
    WIN_H   = 710

    def __init__(self, root):
        self.root        = root
        self.root.title("Basık Ekran Paneli")
        self.root.overrideredirect(True)
        self.root.resizable(False, False)

        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        x  = (sw - self.WIN_W) // 2
        y  = (sh - self.WIN_H) // 2
        self.root.geometry(f"{self.WIN_W}x{self.WIN_H}+{x}+{y}")

        self.orig   = get_current_display_settings()
        self.active = False
        self.sel    = None
        self.cards  = []
        self._min   = False
        
        self.custom_resolutions = []
        self.custom_res_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ozel_cozunurlukler.txt")
        if os.path.exists(self.custom_res_file):
            try:
                with open(self.custom_res_file, "r") as f:
                    for line in f:
                        parts = line.strip().split("x")
                        if len(parts) == 2:
                            rw, rh = int(parts[0]), int(parts[1])
                            self.custom_resolutions.append((rw, rh, get_aspect_label(rw, rh)))
            except Exception:
                pass
        
        self._pulse_t = 0.0
        self._pulse_d = 1

        self._build()
        self._scan()
        
        self.root.after(10,  self._appwindow)
        self.root.after(50,  self._pulse_loop)
        self._start_hotkey_listener()

    def _build(self):
        border = tk.Frame(self.root, bg=self.ACCENT, padx=1, pady=1)
        border.pack(fill="both", expand=True)
        self.m = tk.Frame(border, bg=self.BG)
        self.m.pack(fill="both", expand=True)

        self._titlebar()
        tk.Frame(self.m, bg=self.BORDER, height=1).pack(fill="x")
        self._status_section()
        self._divider()
        self._grid_section()
        self._custom_res_section()
        self._footer()

    def _titlebar(self):
        bar = tk.Frame(self.m, bg=self.BG_BAR, height=48)
        bar.pack(fill="x")
        bar.pack_propagate(False)

        left = tk.Frame(bar, bg=self.BG_BAR)
        left.pack(side="left", fill="y")

        self.logo_canvas = tk.Canvas(left, width=12, height=12, bg=self.BG_BAR, bd=0, highlightthickness=0)
        self.logo_canvas.pack(side="left", padx=(18, 2), pady=18)
        self.logo_canvas.create_oval(2, 2, 10, 10, fill=self.ACCENT, outline="")

        tk.Label(left, text="BASIK EKRAN", font=("Segoe UI", 10, "bold"),
                 fg=self.TEXT, bg=self.BG_BAR).pack(side="left", padx=(6, 2), pady=12)
        tk.Label(left, text="⚡ ROBLOX RIVALS", font=("Segoe UI Semibold", 8, "bold"),
                 fg=self.ACCENT, bg=self.BG_BAR).pack(side="left", padx=(8, 2), pady=13)

        right = tk.Frame(bar, bg=self.BG_BAR)
        right.pack(side="right", padx=12, fill="y")

        def ctrl_btn(text, hover, cmd):
            b = tk.Label(right, text=text, font=("Segoe UI Semibold", 10),
                         fg=self.DIM, bg=self.BG_BAR, cursor="hand2", padx=8)
            b.pack(side="left", pady=12)
            b.bind("<Enter>",    lambda e: b.config(fg=hover))
            b.bind("<Leave>",    lambda e: b.config(fg=self.DIM))
            b.bind("<Button-1>", cmd)

        ctrl_btn("—", "#FFFFFF", self._minimize)
        ctrl_btn("✕", "#FF4B4B", lambda e: self._close())

        for w in (bar, left):
            w.bind("<Button-1>",  self._mv_start)
            w.bind("<B1-Motion>", self._mv_drag)

        self.root.bind("<Map>", self._on_map)

    def _status_section(self):
        sec = tk.Frame(self.m, bg=self.BG)
        sec.pack(fill="x", pady=(20, 8))

        tk.Label(sec, text="MOD DURUMU",
                 font=("Segoe UI Bold", 8), fg="#4E4E6E",
                 bg=self.BG).pack()

        row = tk.Frame(sec, bg=self.BG)
        row.pack(pady=(6, 6))

        self.pulse_canvas = tk.Canvas(row, width=28, height=28, bg=self.BG, highlightthickness=0, bd=0)
        self.pulse_canvas.pack(side="left", padx=(0, 8))

        self.lbl_st = tk.Label(row, text="DEVRE DIŞI",
                               font=("Segoe UI Black", 20),
                               fg=self.DIM, bg=self.BG)
        self.lbl_st.pack(side="left")

        tk.Label(sec, text="Ekran modunu kapatmak için klavyeden F1 tuşuna basabilirsiniz.",
                 font=("Segoe UI Semibold", 8), fg="#4E4E6E", bg=self.BG).pack(pady=(2, 0))

        trow = tk.Frame(self.m, bg=self.BG)
        trow.pack(pady=(6, 4))
        self.toggle = ToggleSwitch(trow, bg=self.BG, command=self._toggled)
        self.toggle.pack()

    def _divider(self):
        f = tk.Frame(self.m, bg=self.BG)
        f.pack(fill="x", padx=24, pady=(6, 6))
        tk.Frame(f, bg=self.BORDER, height=1).pack(fill="x", pady=(0, 6))

        row = tk.Frame(f, bg=self.BG)
        row.pack(fill="x")
        
        tk.Label(row, text="⚡ TARANAN ÇÖZÜNÜRLÜKLER",
                 font=("Segoe UI Bold", 8), fg="#4E4E6E",
                 bg=self.BG).pack(side="left")
                 
        self.lbl_cnt = tk.Label(row, text="Taranıyor...",
                                font=("Segoe UI Bold", 8), fg=self.ACCENT,
                                bg=self.BG)
        self.lbl_cnt.pack(side="right")

    def _grid_section(self):
        outer = tk.Frame(self.m, bg=self.BG)
        outer.pack(fill="both", expand=True, padx=22, pady=(0, 10))

        self.cv  = tk.Canvas(outer, bg=self.BG, highlightthickness=0, bd=0)
        self.sb  = tk.Scrollbar(outer, orient="vertical", command=self.cv.yview)
        self.cv.configure(yscrollcommand=self.sb.set)
        self.cv.pack(side="left", fill="both", expand=True)

        self.cf  = tk.Frame(self.cv, bg=self.BG)
        self._cw = self.cv.create_window((0, 0), window=self.cf, anchor="nw")

        self.cf.bind("<Configure>",  self._cf_cfg)
        self.cv.bind("<Configure>",  self._cv_cfg)
        self.cv.bind("<MouseWheel>",
                     lambda e: self.cv.yview_scroll(-1*(e.delta//120), "units"))

    def _cf_cfg(self, _):
        self.cv.configure(scrollregion=self.cv.bbox("all"))
        if self.cf.winfo_reqheight() > self.cv.winfo_height():
            self.sb.pack(side="right", fill="y")
        else:
            self.sb.pack_forget()

    def _cv_cfg(self, e):
        self.cv.itemconfig(self._cw, width=e.width)

    def _custom_res_section(self):
        sec = tk.Frame(self.m, bg=self.BG, padx=22)
        sec.pack(fill="x", pady=(5, 10))

        # Title
        tk.Label(sec, text="➕ ÖZEL ÇÖZÜNÜRLÜK EKLE",
                 font=("Segoe UI Bold", 8), fg="#4E4E6E",
                 bg=self.BG).pack(anchor="w", pady=(0, 6))

        row = tk.Frame(sec, bg=self.BG)
        row.pack(fill="x")

        # Style entries
        entry_bg = "#0E0E16"
        entry_fg = "#FFFFFF"
        entry_border = "#1B1B26"

        def create_styled_entry(parent, placeholder, width):
            f = tk.Frame(parent, bg=entry_border, padx=1, pady=1)
            e = tk.Entry(f, bg=entry_bg, fg=entry_fg, insertbackground="#FFFFFF",
                         font=("Segoe UI Semibold", 9), bd=0, width=width, justify="center")
            e.pack(ipady=4, padx=1, pady=1)
            
            # Placeholder logic
            e.insert(0, placeholder)
            e.config(fg="#5A5A75")
            
            def on_focus_in(event):
                if e.get() == placeholder:
                    e.delete(0, "end")
                    e.config(fg="#FFFFFF")
            def on_focus_out(event):
                if not e.get():
                    e.insert(0, placeholder)
                    e.config(fg="#5A5A75")
                    
            e.bind("<FocusIn>", on_focus_in)
            e.bind("<FocusOut>", on_focus_out)
            return f, e

        f_w, self.ent_w = create_styled_entry(row, "Genişlik (örn. 1350)", 16)
        f_w.pack(side="left", expand=True, fill="x", padx=(0, 6))

        f_h, self.ent_h = create_styled_entry(row, "Yükseklik (örn. 1080)", 16)
        f_h.pack(side="left", expand=True, fill="x", padx=(0, 6))

        # Add Button (Premium looking flat button)
        btn_border = tk.Frame(row, bg=self.ACCENT, padx=1, pady=1)
        btn_border.pack(side="left", padx=(2, 0))

        btn = tk.Label(btn_border, text="Ekle", font=("Segoe UI Bold", 9),
                       fg="#000000", bg=self.ACCENT, cursor="hand2", padx=16, pady=4)
        btn.pack()

        def on_enter(e):
            btn.config(bg="#33f5ff")
        def on_leave(e):
            btn.config(bg=self.ACCENT)
        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        btn.bind("<Button-1>", lambda e: self._add_custom_resolution())

    def _add_custom_resolution(self):
        w_str = self.ent_w.get().strip()
        h_str = self.ent_h.get().strip()
        
        # Check placeholders
        if w_str == "Genişlik (örn. 1350)" or h_str == "Yükseklik (örn. 1080)":
            messagebox.showwarning("Geçersiz Giriş", "Lütfen genişlik ve yükseklik değerlerini girin.")
            return

        try:
            rw = int(w_str)
            rh = int(h_str)
        except ValueError:
            messagebox.showwarning("Geçersiz Giriş", "Genişlik ve yükseklik sayısal olmalıdır.")
            return

        if rw <= 0 or rh <= 0:
            messagebox.showwarning("Geçersiz Giriş", "Çözünürlük değerleri sıfırdan büyük olmalıdır.")
            return

        # Check if already exists in scan or cards
        exists = False
        for card in self.cards:
            if card.rw == rw and card.rh == rh:
                exists = True
                # Select it
                self._card_click(card)
                break
                
        if exists:
            messagebox.showinfo("Bilgi", "Bu çözünürlük zaten listede bulunuyor.")
            return

        # Calculate Aspect ratio
        asp = get_aspect_label(rw, rh)
        
        # Insert
        self.custom_resolutions.append((rw, rh, asp))
        
        # Persist to file
        try:
            with open(self.custom_res_file, "a") as f:
                f.write(f"{rw}x{rh}\n")
        except Exception:
            pass
            
        # Refresh the scan grid
        self._scan()
        
        # Select the newly added resolution card
        for card in self.cards:
            if card.rw == rw and card.rh == rh:
                self._card_click(card)
                break

        # Clear inputs
        self.ent_w.delete(0, "end")
        self.ent_w.insert(0, "Genişlik (örn. 1350)")
        self.ent_w.config(fg="#5A5A75")
        self.ent_h.delete(0, "end")
        self.ent_h.insert(0, "Yükseklik (örn. 1080)")
        self.ent_h.config(fg="#5A5A75")
        
        # Set focus to root to remove focus from fields
        self.root.focus_set()

    def _footer(self):
        tk.Frame(self.m, bg=self.BORDER, height=1).pack(fill="x")
        foot = tk.Frame(self.m, bg=self.BG_FOOT)
        foot.pack(fill="x")

        if self.orig:
            s = self.orig
            nat = f"Monitör Orijinal Modu: {s['width']}x{s['height']} @ {s['frequency']}Hz"
        else:
            nat = "Monitör verisi okunamadı"

        tk.Label(foot, text=nat, font=("Segoe UI", 7),
                 fg=self.TDIM, bg=self.BG_FOOT).pack(side="left", padx=18, pady=10)
        tk.Label(foot, text="DPI Aware", font=("Segoe UI Bold", 7),
                 fg=self.ACCENT, bg=self.BG_FOOT).pack(side="right", padx=18, pady=10)

    def _scan(self):
        for w in self.cf.winfo_children():
            w.destroy()
        self.cards, self.sel = [], None

        if not self.orig:
            self.lbl_cnt.config(text="Tarama Başarısız")
            return

        all_res = scan_all_resolutions()
        basik   = get_basik_resolutions(self.orig["width"], self.orig["height"], all_res)

        # Merge with user's custom resolutions
        for rw, rh, asp in self.custom_resolutions:
            if not any(x[0] == rw and x[1] == rh for x in basik):
                basik.append((rw, rh, asp))
        
        # Sort descending by width
        basik.sort(key=lambda x: -x[0])

        if not basik:
            lbl = tk.Label(self.cf,
                           text="Monitörünüz için uygun basık mod bulunamadı.\n\nLütfen ekran kartı ayarlarınızdan\n1080x1080 veya 1440x1080\nÖzel Çözünürlük olarak ekleyin.",
                           font=("Segoe UI Semibold", 9), fg=self.TSUB, bg=self.BG,
                           justify="center")
                           
            lbl.pack(expand=True, pady=40)
            self.lbl_cnt.config(text="Bulunamadı")
            return

        COLS = 2
        for i, (rw, rh, asp) in enumerate(basik):
            r, c = divmod(i, COLS)
            
            desc_text = DESCS.get((rw, rh), "Alternatif Basık")
            
            card = ResCard(self.cf,
                           rw=rw, rh=rh,
                           aspect=asp,
                           desc=desc_text,
                           command=self._card_click)
                           
            card.grid(row=r, column=c, padx=6, pady=6, sticky="nsew")
            self.cards.append(card)

        self.cf.columnconfigure(0, weight=1)
        self.cf.columnconfigure(1, weight=1)

        if self.cards:
            self.cards[0].select(True)
            self.sel = self.cards[0]

        self.lbl_cnt.config(text=f"{len(basik)} Çözünürlük")

    def _card_click(self, card):
        for c in self.cards:
            c.select(False)
        card.select(True)
        self.sel = card
        if self.active:
            self._apply()

    def _toggled(self, on):
        self.active = on
        if on:
            self._apply()
        else:
            self._revert()

    def _apply(self):
        if not self.orig:
            messagebox.showerror("Hata", "Orijinal ekran çözünürlüğü okunamadı.")
            return
        if not self.sel:
            messagebox.showerror("Hata", "Lütfen bir çözünürlük seçin.")
            self._fail_toggle()
            return

        result = change_display_resolution(
            self.sel.rw, self.sel.rh,
            self.orig.get("frequency")
        )
        if result == 0:
            self.lbl_st.config(text="AKTİF", fg=self.ACCENT)
            self.active = True
            speak_async("on")
        else:
            messagebox.showwarning(
                "Çözünürlük Hatası",
                f"Çözünürlük değiştirilemedi!  (Kod: {result})\n"
                f"{self.sel.rw}x{self.sel.rh} bu monitör için geçersiz olabilir.\n\n"
                "Ekran kartı yazılımından özel çözünürlük olarak ekleyin."
            )
            self._fail_toggle()

    def _revert(self, announce=True):
        user32.ChangeDisplaySettingsA(None, 0)
        self.lbl_st.config(text="DEVRE DIŞI", fg=self.DIM)
        self.active = False
        if announce:
            speak_async("off")

    def _fail_toggle(self):
        self.active = False
        self.toggle.set_state(False)
        self.lbl_st.config(text="DEVRE DIŞI", fg=self.DIM)

    def on_f1_pressed(self):
        if self.active:
            self.root.after(0, lambda: self.toggle.set_state(False, animate=True))
            self.root.after(0, lambda: self._revert(announce=True))

    def _start_hotkey_listener(self):
        def listener():
            VK_F1 = 0x70
            was_pressed = False
            while True:
                state = user32.GetAsyncKeyState(VK_F1)
                is_pressed = bool(state & 0x8000)
                if is_pressed and not was_pressed:
                    self.on_f1_pressed()
                was_pressed = is_pressed
                time.sleep(0.04)
                
        t = threading.Thread(target=listener, daemon=True)
        t.start()

    def _pulse_loop(self):
        self.pulse_canvas.delete("all")
        cx, cy = 14, 14

        if self.active:
            self._pulse_t += self._pulse_d * 0.05
            if self._pulse_t >= 1.0:
                self._pulse_t, self._pulse_d = 1.0, -1
            elif self._pulse_t <= 0.0:
                self._pulse_t, self._pulse_d = 0.0, 1

            r_outer = 5 + int(self._pulse_t * 5)
            g_val   = int(150 + self._pulse_t * 90)
            b_val   = int(200 + self._pulse_t * 54)
            color_hex = f"#00{g_val:02x}{b_val:02x}"
            
            self.pulse_canvas.create_oval(cx-r_outer, cy-r_outer, cx+r_outer, cy+r_outer,
                                          fill="", outline=color_hex, width=1.5)
            self.pulse_canvas.create_oval(cx-4, cy-4, cx+4, cy+4, fill=self.ACCENT, outline="")
        else:
            self.pulse_canvas.create_oval(cx-5, cy-5, cx+5, cy+5, fill="", outline=self.DIM, width=1.5)

        self.root.after(35, self._pulse_loop)

    def _mv_start(self, e):
        self.root._mx = e.x
        self.root._my = e.y

    def _mv_drag(self, e):
        dx = e.x - self.root._mx
        dy = e.y - self.root._my
        self.root.geometry(f"+{self.root.winfo_x()+dx}+{self.root.winfo_y()+dy}")

    def _minimize(self, _=None):
        self._min = True
        self.root.overrideredirect(False)
        self.root.wm_state("iconic")

    def _on_map(self, e):
        if e.widget is not self.root:
            return
        if self._min:
            self._min = False
            return
        self.root.overrideredirect(True)

    def _appwindow(self):
        GWL_EXSTYLE      = -20
        WS_EX_APPWINDOW  = 0x00040000
        WS_EX_TOOLWINDOW = 0x00000080
        try:
            self.root.update()
            hwnd = user32.GetParent(self.root.winfo_id())
            if hwnd:
                s = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                s = (s & ~WS_EX_TOOLWINDOW) | WS_EX_APPWINDOW
                user32.SetWindowLongW(hwnd, GWL_EXSTYLE, s)
            self.root.wm_withdraw()
            self.root.after(10, self.root.wm_deiconify)
        except Exception as ex:
            print("AppWindow err:", ex)

    def _close(self):
        try:
            self._revert(announce=False)
        except Exception:
            pass
        self.root.destroy()


# ==============================================================================
# ENTRY POINT
# ==============================================================================

if __name__ == "__main__":
    log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hata_gunlugu.txt")
    sys.stdout = open(log_path, "w", encoding="utf-8", buffering=1)
    sys.stderr = sys.stdout

    root = tk.Tk()
    app  = App(root)

    def _on_exit():
        try:
            app._revert(announce=False)
        except Exception:
            pass
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", _on_exit)
    root.mainloop()
