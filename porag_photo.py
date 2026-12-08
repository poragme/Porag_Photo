#!/usr/bin/env python3
"""Porag Photo - a free, full-featured photo editor.
Developed by Porag Apps. No locked features: everything works, for free.
"""
import os
import sys
import math
import json

# --- locate bundled resources (works from source tree and installed tree) ---
_HERE = os.path.dirname(os.path.abspath(__file__))
for _cand in (os.path.join(_HERE, "vendor"), "/usr/lib/porag-photo/vendor"):
    if os.path.isdir(_cand) and _cand not in sys.path:
        sys.path.insert(0, _cand)

ASSET_DIR = None
for _cand in (os.environ.get("PORAG_PHOTO_ASSETS", ""),
              os.path.join(_HERE, "assets"),
              "/usr/share/porag-photo/assets"):
    if _cand and os.path.isdir(_cand):
        ASSET_DIR = _cand
        break

import tkinter as tk
from tkinter import ttk, filedialog, colorchooser, messagebox, simpledialog

from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageOps, ImageTk, ImageFont

APP_NAME = "Porag Photo"
APP_VERSION = "1.0.0"

# ----------------------------------------------------------------------------
# Dark professional theme
# ----------------------------------------------------------------------------
C_BG      = "#232323"
C_PANEL   = "#2e2e2e"
C_PANEL2  = "#3a3a3a"
C_CANVAS  = "#1a1a1a"
C_TEXT    = "#d6d6d6"
C_DIM     = "#9a9a9a"
C_ACCENT  = "#3d8bfd"
C_ACTIVE  = "#4a4a4a"
C_BORDER  = "#151515"

TOOLS = [
    ("move",       "Move"),
    ("brush",      "Brush"),
    ("pencil",     "Pencil"),
    ("eraser",     "Eraser"),
    ("fill",       "Fill Bucket"),
    ("eyedropper", "Eyedropper"),
    ("text",       "Text"),
    ("rect",       "Rectangle"),
    ("ellipse",    "Ellipse"),
    ("line",       "Line"),
    ("crop",       "Crop"),
    ("zoom",       "Zoom"),
]


def hex_to_rgba(h, alpha=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


class Layer:
    _counter = 0

    def __init__(self, name, image, opacity=100, visible=True):
        self.name = name
        self.image = image            # RGBA, document-sized
        self.opacity = opacity        # 0..100
        self.visible = visible


class PoragPhoto(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} {APP_VERSION}")
        self.geometry("1440x900")
        self.configure(bg=C_BG)
        self.minsize(1024, 640)

        # document state
        self.doc_w, self.doc_h = 1024, 768
        self.layers = []
        self.active = 0
        self.filename = None

        # tool state
        self.tool = "brush"
        self.fg_color = "#ffffff"
        self.brush_size = tk.IntVar(value=24)
        self.brush_opacity = tk.IntVar(value=100)
        self.zoom = 1.0

        # history
        self.undo_stack = []
        self.redo_stack = []

        # drawing state
        self._last = None
        self._drag_start = None
        self._preview_id = None
        self._stroke_snapshot_done = False

        # adjustment preview state
        self._adj_base = None

        self._build_ui()
        self.new_document(1024, 768, "#ffffff", ask=False)
        self._bind_keys()

    # ------------------------------------------------------------------ UI --
    def _build_ui(self):
        self._build_menu()
        self._build_options_bar()

        body = tk.Frame(self, bg=C_BG)
        body.pack(fill="both", expand=True)

        self._build_toolbar(body)

        # center canvas area
        center = tk.Frame(body, bg=C_CANVAS)
        center.pack(side="left", fill="both", expand=True)
        self.canvas = tk.Canvas(center, bg=C_CANVAS, highlightthickness=0,
                                cursor="crosshair")
        hbar = tk.Scrollbar(center, orient="horizontal",
                            command=self.canvas.xview)
        vbar = tk.Scrollbar(center, orient="vertical",
                            command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=hbar.set, yscrollcommand=vbar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vbar.grid(row=0, column=1, sticky="ns")
        hbar.grid(row=1, column=0, sticky="ew")
        center.grid_rowconfigure(0, weight=1)
        center.grid_columnconfigure(0, weight=1)
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Motion>", self._on_move)

        self._build_right_panels(body)
        self._build_statusbar()

    def _mk_button(self, parent, text, cmd, width=None, bg=C_PANEL2):
        return tk.Button(parent, text=text, command=cmd, bg=bg, fg=C_TEXT,
                         activebackground=C_ACTIVE, activeforeground="#ffffff",
                         relief="flat", bd=0, padx=6, pady=3,
                         font=("DejaVu Sans", 9), width=width or 0,
                         highlightthickness=1, highlightbackground=C_BORDER)

    def _build_menu(self):
        menubar = tk.Menu(self, bg=C_PANEL, fg=C_TEXT, activebackground=C_ACCENT,
                          bd=0)
        self.configure(menu=menubar)

        m_file = tk.Menu(menubar, tearoff=0, bg=C_PANEL, fg=C_TEXT,
                         activebackground=C_ACCENT)
        m_file.add_command(label="New...", command=self.dialog_new)
        m_file.add_command(label="Open...", command=self.dialog_open)
        m_file.add_separator()
        m_file.add_command(label="Save", command=self.save)
        m_file.add_command(label="Save As...", command=self.dialog_save_as)
        m_file.add_separator()
        m_file.add_command(label="Exit", command=self.destroy)
        menubar.add_cascade(label="File", menu=m_file)

        m_edit = tk.Menu(menubar, tearoff=0, bg=C_PANEL, fg=C_TEXT,
                         activebackground=C_ACCENT)
        m_edit.add_command(label="Undo", command=self.undo)
        m_edit.add_command(label="Redo", command=self.redo)
        menubar.add_cascade(label="Edit", menu=m_edit)

        m_img = tk.Menu(menubar, tearoff=0, bg=C_PANEL, fg=C_TEXT,
                        activebackground=C_ACCENT)
        m_img.add_command(label="Resize...", command=self.dialog_resize)
        m_img.add_command(label="Rotate 90 Left", command=lambda: self.rotate(-90))
        m_img.add_command(label="Rotate 90 Right", command=lambda: self.rotate(90))
        m_img.add_command(label="Flip Horizontal", command=self.flip_h)
        m_img.add_command(label="Flip Vertical", command=self.flip_v)
        menubar.add_cascade(label="Image", menu=m_img)

        m_adj = tk.Menu(menubar, tearoff=0, bg=C_PANEL, fg=C_TEXT,
                        activebackground=C_ACCENT)
        m_adj.add_command(label="Auto Contrast",
                          command=lambda: self.apply_op(ImageOps.autocontrast, "Auto Contrast"))
        m_adj.add_command(label="Equalize",
                          command=lambda: self.apply_op(ImageOps.equalize, "Equalize"))
        m_adj.add_command(label="Posterize",
                          command=lambda: self.apply_op(lambda im: ImageOps.posterize(im.convert("RGB"), 4).convert("RGBA"), "Posterize"))
        m_adj.add_command(label="Solarize",
                          command=lambda: self.apply_op(lambda im: ImageOps.solarize(im.convert("RGB"), 128).convert("RGBA"), "Solarize"))
        menubar.add_cascade(label="Adjustments", menu=m_adj)

        m_filt = tk.Menu(menubar, tearoff=0, bg=C_PANEL, fg=C_TEXT,
                         activebackground=C_ACCENT)
        for label, fn in self._filter_defs():
            m_filt.add_command(label=label,
                               command=lambda f=fn, l=label: self.apply_filter(f, l))
        m_filt.add_separator()
        m_presets = tk.Menu(m_filt, tearoff=0, bg=C_PANEL, fg=C_TEXT,
                            activebackground=C_ACCENT)
        for name, params in self._load_presets().items():
            m_presets.add_command(
                label=name,
                command=lambda p=params, n=name: self.apply_preset(p, n))
        m_filt.add_cascade(label="Presets", menu=m_presets)
        menubar.add_cascade(label="Filters", menu=m_filt)

        if ASSET_DIR:
            m_assets = tk.Menu(menubar, tearoff=0, bg=C_PANEL, fg=C_TEXT,
                               activebackground=C_ACCENT)
            m_assets.add_command(label="Asset Library...",
                                 command=self.open_asset_library)
            m_assets.add_command(label="Open Sample Photo",
                                 command=self.open_sample_photo)
            m_assets.add_command(label="Insert Texture as Layer",
                                 command=lambda: self.insert_asset("textures"))
            m_assets.add_command(label="Insert Overlay as Layer",
                                 command=lambda: self.insert_asset("overlays"))
            menubar.add_cascade(label="Assets", menu=m_assets)

        m_help = tk.Menu(menubar, tearoff=0, bg=C_PANEL, fg=C_TEXT,
                         activebackground=C_ACCENT)
        m_help.add_command(label="About Porag Photo", command=self.about)
        menubar.add_cascade(label="Help", menu=m_help)

    def _build_options_bar(self):
        bar = tk.Frame(self, bg=C_PANEL, height=38)
        bar.pack(fill="x", side="top")
        tk.Label(bar, text="Tool:", bg=C_PANEL, fg=C_DIM,
                 font=("DejaVu Sans", 9)).pack(side="left", padx=(10, 2))
        self.tool_label = tk.Label(bar, text="Brush", bg=C_PANEL, fg=C_TEXT,
                                   font=("DejaVu Sans", 9, "bold"))
        self.tool_label.pack(side="left", padx=(0, 14))

        tk.Label(bar, text="Size", bg=C_PANEL, fg=C_DIM,
                 font=("DejaVu Sans", 9)).pack(side="left")
        tk.Scale(bar, from_=1, to=200, orient="horizontal", variable=self.brush_size,
                 bg=C_PANEL, fg=C_TEXT, highlightthickness=0, troughcolor=C_PANEL2,
                 length=140, sliderlength=14, showvalue=True,
                 font=("DejaVu Sans", 8)).pack(side="left", padx=4)

        tk.Label(bar, text="Opacity", bg=C_PANEL, fg=C_DIM,
                 font=("DejaVu Sans", 9)).pack(side="left", padx=(10, 0))
        tk.Scale(bar, from_=1, to=100, orient="horizontal",
                 variable=self.brush_opacity,
                 bg=C_PANEL, fg=C_TEXT, highlightthickness=0, troughcolor=C_PANEL2,
                 length=110, sliderlength=14, showvalue=True,
                 font=("DejaVu Sans", 8)).pack(side="left", padx=4)

        tk.Label(bar, text="Color", bg=C_PANEL, fg=C_DIM,
                 font=("DejaVu Sans", 9)).pack(side="left", padx=(14, 4))
        self.fg_swatch = tk.Button(bar, bg=self.fg_color, width=3,
                                   relief="raised", bd=1,
                                   command=self.choose_color)
        self.fg_swatch.pack(side="left")
        tk.Label(bar, text=self.fg_color, bg=C_PANEL, fg=C_TEXT,
                 font=("DejaVu Sans", 9)).pack(side="left", padx=4)
        self.fg_hex_label = bar.winfo_children()[-1]

        zf = tk.Frame(bar, bg=C_PANEL)
        zf.pack(side="right", padx=8)
        self._mk_button(zf, "-", lambda: self.set_zoom(self.zoom / 1.25), width=2).pack(side="left", padx=1)
        self.zoom_label = tk.Label(zf, text="100%", bg=C_PANEL, fg=C_TEXT,
                                   font=("DejaVu Sans", 9), width=5)
        self.zoom_label.pack(side="left")
        self._mk_button(zf, "+", lambda: self.set_zoom(self.zoom * 1.25), width=2).pack(side="left", padx=1)
        self._mk_button(zf, "Fit", self.zoom_fit, width=4).pack(side="left", padx=(6, 0))

    def _build_toolbar(self, parent):
        bar = tk.Frame(parent, bg=C_PANEL, width=104)
        bar.pack(side="left", fill="y")
        bar.pack_propagate(False)
        tk.Label(bar, text="TOOLS", bg=C_PANEL, fg=C_DIM,
                 font=("DejaVu Sans", 8, "bold")).pack(pady=(8, 4))
        self.tool_buttons = {}
        for key, label in TOOLS:
            b = self._mk_button(bar, label,
                                lambda k=key: self.set_tool(k), width=13)
            b.pack(padx=6, pady=2, fill="x")
            self.tool_buttons[key] = b
        self._highlight_tool()

    def _build_right_panels(self, parent):
        panel = tk.Frame(parent, bg=C_PANEL, width=264)
        panel.pack(side="right", fill="y")
        panel.pack_propagate(False)

        # ---- Layers ----
        tk.Label(panel, text="LAYERS", bg=C_PANEL, fg=C_TEXT,
                 font=("DejaVu Sans", 9, "bold")).pack(anchor="w", padx=10, pady=(10, 2))
        self.layer_list = tk.Listbox(panel, bg=C_PANEL2, fg=C_TEXT,
                                     selectbackground=C_ACCENT,
                                     highlightthickness=0, bd=0, height=7,
                                     font=("DejaVu Sans", 9),
                                     activestyle="none")
        self.layer_list.pack(fill="x", padx=10)
        self.layer_list.bind("<<ListboxSelect>>", self._on_layer_select)
        btns = tk.Frame(panel, bg=C_PANEL)
        btns.pack(fill="x", padx=10, pady=4)
        self._mk_button(btns, "Add", self.add_layer, width=4).pack(side="left", padx=1)
        self._mk_button(btns, "Duplicate", self.duplicate_layer, width=8).pack(side="left", padx=1)
        self._mk_button(btns, "Delete", self.delete_layer, width=6).pack(side="left", padx=1)
        self._mk_button(btns, "Hide", self.toggle_layer_visible, width=4).pack(side="left", padx=1)
        tk.Label(panel, text="Layer opacity", bg=C_PANEL, fg=C_DIM,
                 font=("DejaVu Sans", 8)).pack(anchor="w", padx=10)
        self.layer_opacity = tk.IntVar(value=100)
        tk.Scale(panel, from_=0, to=100, orient="horizontal",
                 variable=self.layer_opacity, command=self._on_layer_opacity,
                 bg=C_PANEL, fg=C_TEXT, highlightthickness=0,
                 troughcolor=C_PANEL2, sliderlength=14,
                 font=("DejaVu Sans", 8)).pack(fill="x", padx=10)

        tk.Frame(panel, bg=C_BORDER, height=1).pack(fill="x", pady=8)

        # ---- Adjustments ----
        tk.Label(panel, text="ADJUSTMENTS", bg=C_PANEL, fg=C_TEXT,
                 font=("DejaVu Sans", 9, "bold")).pack(anchor="w", padx=10)
        self.adj_vars = {}
        for name, lo, hi, default in (("Brightness", 20, 200, 100),
                                      ("Contrast", 20, 200, 100),
                                      ("Saturation", 0, 200, 100),
                                      ("Sharpness", 0, 300, 100)):
            tk.Label(panel, text=name, bg=C_PANEL, fg=C_DIM,
                     font=("DejaVu Sans", 8)).pack(anchor="w", padx=10)
            v = tk.IntVar(value=default)
            self.adj_vars[name] = v
            tk.Scale(panel, from_=lo, to=hi, orient="horizontal", variable=v,
                     command=lambda _e: self._adj_preview(),
                     bg=C_PANEL, fg=C_TEXT, highlightthickness=0,
                     troughcolor=C_PANEL2, sliderlength=14,
                     font=("DejaVu Sans", 8)).pack(fill="x", padx=10)
        abtns = tk.Frame(panel, bg=C_PANEL)
        abtns.pack(fill="x", padx=10, pady=4)
        self._mk_button(abtns, "Apply", self._adj_apply, width=8).pack(side="left", padx=1)
        self._mk_button(abtns, "Reset", self._adj_reset, width=8).pack(side="left", padx=1)

        tk.Frame(panel, bg=C_BORDER, height=1).pack(fill="x", pady=8)

        # ---- Filters ----
        tk.Label(panel, text="FILTERS", bg=C_PANEL, fg=C_TEXT,
                 font=("DejaVu Sans", 9, "bold")).pack(anchor="w", padx=10)
        grid = tk.Frame(panel, bg=C_PANEL)
        grid.pack(fill="x", padx=10, pady=4)
        defs = self._filter_defs()
        for i, (label, fn) in enumerate(defs):
            self._mk_button(grid, label,
                            lambda f=fn, l=label: self.apply_filter(f, l),
                            width=11).grid(row=i // 2, column=i % 2, padx=2, pady=2)

    def _build_statusbar(self):
        bar = tk.Frame(self, bg=C_PANEL, height=24)
        bar.pack(fill="x", side="bottom")
        self.status_left = tk.Label(bar, text="", bg=C_PANEL, fg=C_DIM,
                                    font=("DejaVu Sans", 9))
        self.status_left.pack(side="left", padx=10)
        self.status_right = tk.Label(bar, text="", bg=C_PANEL, fg=C_DIM,
                                     font=("DejaVu Sans", 9))
        self.status_right.pack(side="right", padx=10)

    def _bind_keys(self):
        self.bind_all("<Control-z>", lambda e: self.undo())
        self.bind_all("<Control-y>", lambda e: self.redo())
        self.bind_all("<Control-s>", lambda e: self.save())
        self.bind_all("<Control-o>", lambda e: self.dialog_open())
        self.bind_all("<Control-n>", lambda e: self.dialog_new())

    # ------------------------------------------------------------- document --
    def composite(self):
        base = Image.new("RGBA", (self.doc_w, self.doc_h), (0, 0, 0, 0))
        for layer in self.layers:
            if not layer.visible:
                continue
            img = layer.image
            if layer.opacity < 100:
                img = img.copy()
                alpha = img.getchannel("A").point(
                    lambda a: int(a * layer.opacity / 100))
                img.putalpha(alpha)
            base = Image.alpha_composite(base, img)
        return base

    def new_document(self, w, h, bg, ask=True):
        if ask:
            self.push_history()
        self.doc_w, self.doc_h = int(w), int(h)
        img = Image.new("RGBA", (self.doc_w, self.doc_h), hex_to_rgba(bg))
        self.layers = [Layer("Background", img)]
        self.active = 0
        self.filename = None
        self.undo_stack.clear()
        self.redo_stack.clear()
        self._adj_base = None
        self.refresh_all()
        self.zoom_fit()

    def open_image(self, path):
        im = Image.open(path)
        im = im.convert("RGBA")
        self.doc_w, self.doc_h = im.size
        self.layers = [Layer(os.path.basename(path), im)]
        self.active = 0
        self.filename = path
        self.undo_stack.clear()
        self.redo_stack.clear()
        self._adj_base = None
        self.title(f"{APP_NAME} {APP_VERSION} - {os.path.basename(path)}")
        self.refresh_all()
        self.zoom_fit()

    def save_to(self, path):
        flat = self.composite()
        ext = os.path.splitext(path)[1].lower()
        if ext in (".jpg", ".jpeg"):
            bg = Image.new("RGB", flat.size, (255, 255, 255))
            bg.paste(flat, mask=flat.getchannel("A"))
            bg.save(path, quality=95)
        elif ext == ".bmp":
            flat.convert("RGB").save(path)
        else:
            flat.save(path)
        self.filename = path
        self.title(f"{APP_NAME} {APP_VERSION} - {os.path.basename(path)}")

    # -------------------------------------------------------------- history --
    def _snapshot(self):
        return (self.doc_w, self.doc_h,
                [(l.name, l.image.copy(), l.opacity, l.visible)
                 for l in self.layers],
                self.active)

    def _restore(self, snap):
        self.doc_w, self.doc_h, layers, self.active = snap
        self.layers = [Layer(n, im, op, vis) for (n, im, op, vis) in layers]
        self._adj_base = None
        self.refresh_all()

    def push_history(self):
        self.undo_stack.append(self._snapshot())
        if len(self.undo_stack) > 25:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

    def undo(self):
        if not self.undo_stack:
            return
        self.redo_stack.append(self._snapshot())
        self._restore(self.undo_stack.pop())

    def redo(self):
        if not self.redo_stack:
            return
        self.undo_stack.append(self._snapshot())
        self._restore(self.redo_stack.pop())

    # -------------------------------------------------------------- display --
    def refresh_all(self):
        self._refresh_layer_list()
        self._adj_base = None
        self.refresh_canvas()
        self._update_status()

    def refresh_canvas(self):
        comp = self.composite()
        if self._adj_base is not None:
            comp = self._adjusted_composite(comp)
        dw = max(1, int(self.doc_w * self.zoom))
        dh = max(1, int(self.doc_h * self.zoom))
        resample = Image.NEAREST if self.zoom < 1 else Image.BILINEAR
        disp = comp.resize((dw, dh), resample)
        # checkerboard behind transparency
        board = Image.new("RGBA", (dw, dh), (70, 70, 70, 255))
        cell = 12
        d = ImageDraw.Draw(board)
        for y in range(0, dh, cell):
            for x in range(0, dw, cell):
                if (x // cell + y // cell) % 2 == 0:
                    d.rectangle([x, y, x + cell - 1, y + cell - 1],
                                fill=(95, 95, 95, 255))
        board.alpha_composite(disp)
        self._photo = ImageTk.PhotoImage(board)
        self.canvas.delete("docimg")
        self.canvas.create_image(0, 0, anchor="nw", image=self._photo,
                                 tags="docimg")
        self.canvas.configure(scrollregion=(0, 0, dw, dh))
        self.zoom_label.configure(text=f"{int(self.zoom * 100)}%")
        self._update_status()

    def _adjusted_composite(self, comp):
        # apply current adjustment sliders to the active layer region only:
        # rebuild composite with adjusted active layer
        base = Image.new("RGBA", (self.doc_w, self.doc_h), (0, 0, 0, 0))
        for i, layer in enumerate(self.layers):
            if not layer.visible:
                continue
            img = layer.image
            if i == self.active:
                img = self._apply_adj_values(img)
            if layer.opacity < 100:
                img = img.copy()
                img.putalpha(img.getchannel("A").point(
                    lambda a: int(a * layer.opacity / 100)))
            base = Image.alpha_composite(base, img)
        return base

    def _apply_adj_values(self, img):
        out = img
        b = self.adj_vars["Brightness"].get() / 100.0
        c = self.adj_vars["Contrast"].get() / 100.0
        s = self.adj_vars["Saturation"].get() / 100.0
        sh = self.adj_vars["Sharpness"].get() / 100.0
        if b != 1.0:
            out = ImageEnhance.Brightness(out).enhance(b)
        if c != 1.0:
            out = ImageEnhance.Contrast(out).enhance(c)
        if s != 1.0:
            out = ImageEnhance.Color(out).enhance(s)
        if sh != 1.0:
            out = ImageEnhance.Sharpness(out).enhance(sh)
        return out

    def _adj_preview(self):
        if self._adj_base is None:
            self._adj_base = self.layers[self.active].image.copy()
        self.refresh_canvas()

    def _adj_apply(self):
        if self._adj_base is None:
            return
        self.push_history()
        self.layers[self.active].image = self._apply_adj_values(self._adj_base)
        self._adj_base = None
        for v in self.adj_vars.values():
            v.set(100)
        self.adj_vars["Saturation"].set(100)
        self.refresh_canvas()

    def _adj_reset(self):
        self._adj_base = None
        for v in self.adj_vars.values():
            v.set(100)
        self.refresh_canvas()

    def _update_status(self):
        self.status_left.configure(
            text=f"Image: {self.doc_w} x {self.doc_h} px   "
                 f"Layers: {len(self.layers)}   Zoom: {int(self.zoom * 100)}%")

    # ---------------------------------------------------------------- tools --
    def set_tool(self, key):
        self.tool = key
        self.tool_label.configure(text=dict(TOOLS)[key])
        self._highlight_tool()

    def _highlight_tool(self):
        for key, b in self.tool_buttons.items():
            b.configure(bg=C_ACCENT if key == self.tool else C_PANEL2,
                        fg="#ffffff" if key == self.tool else C_TEXT)

    def choose_color(self):
        _rgb, hx = colorchooser.askcolor(color=self.fg_color,
                                         title="Choose color")
        if hx:
            self.fg_color = hx
            self.fg_swatch.configure(bg=hx)
            self.fg_hex_label.configure(text=hx)

    def set_zoom(self, z):
        self.zoom = max(0.05, min(8.0, z))
        self.refresh_canvas()

    def zoom_fit(self):
        self.update_idletasks()
        cw = max(50, self.canvas.winfo_width() - 8)
        ch = max(50, self.canvas.winfo_height() - 8)
        self.zoom = max(0.05, min(cw / self.doc_w, ch / self.doc_h, 4.0))
        self.refresh_canvas()

    def _to_image(self, event):
        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)
        return (cx / self.zoom, cy / self.zoom)

    def _on_move(self, event):
        x, y = self._to_image(event)
        self.status_right.configure(text=f"X: {int(x)}   Y: {int(y)}")

    def _on_press(self, event):
        x, y = self._to_image(event)
        self._drag_start = (x, y)
        self._last = (x, y)
        self._stroke_snapshot_done = False
        layer = self.layers[self.active]
        if self.tool == "eyedropper":
            comp = self.composite()
            ix, iy = int(x), int(y)
            if 0 <= ix < self.doc_w and 0 <= iy < self.doc_h:
                r, g, b, a = comp.getpixel((ix, iy))
                self.fg_color = f"#{r:02x}{g:02x}{b:02x}"
                self.fg_swatch.configure(bg=self.fg_color)
                self.fg_hex_label.configure(text=self.fg_color)
        elif self.tool == "zoom":
            if event.state & 0x0008:  # Alt
                self.set_zoom(self.zoom / 1.25)
            else:
                self.set_zoom(self.zoom * 1.25)
        elif self.tool == "fill":
            self.push_history()
            d = ImageDraw.Draw(layer.image)
            d.floodfill((int(x), int(y)),
                        hex_to_rgba(self.fg_color, self.brush_opacity.get() * 255 // 100),
                        thresh=40)
            self.refresh_canvas()
        elif self.tool == "text":
            self._place_text(x, y)
        elif self.tool == "move":
            self.push_history()
            self._stroke_snapshot_done = True

    def _on_drag(self, event):
        if self._drag_start is None:
            return
        x, y = self._to_image(event)
        layer = self.layers[self.active]
        if self.tool in ("brush", "pencil", "eraser"):
            if not self._stroke_snapshot_done:
                self.push_history()
                self._stroke_snapshot_done = True
            size = self.brush_size.get() if self.tool != "pencil" else max(1, self.brush_size.get() // 4)
            self._stroke(layer, self._last, (x, y), size)
            self._last = (x, y)
            self.refresh_canvas()
        elif self.tool == "move":
            dx = int(x - self._last[0])
            dy = int(y - self._last[1])
            if dx or dy:
                moved = Image.new("RGBA", layer.image.size, (0, 0, 0, 0))
                moved.paste(layer.image, (dx, dy))
                layer.image = moved
                self._last = (x, y)
                self.refresh_canvas()
        elif self.tool in ("rect", "ellipse", "line", "crop"):
            self._draw_preview()

    def _stroke(self, layer, p0, p1, size):
        if self.tool == "eraser":
            alpha = layer.image.getchannel("A")
            d = ImageDraw.Draw(alpha)
            d.line([p0, p1], fill=0, width=size, joint="curve")
            r = size / 2
            d.ellipse([p1[0] - r, p1[1] - r, p1[0] + r, p1[1] + r], fill=0)
            layer.image.putalpha(alpha)
        else:
            d = ImageDraw.Draw(layer.image, "RGBA")
            col = hex_to_rgba(self.fg_color,
                              self.brush_opacity.get() * 255 // 100)
            d.line([p0, p1], fill=col, width=size, joint="curve")
            r = size / 2
            d.ellipse([p1[0] - r, p1[1] - r, p1[0] + r, p1[1] + r], fill=col)

    def _draw_preview(self):
        if self._preview_id:
            self.canvas.delete(self._preview_id)
        x0 = self._drag_start[0] * self.zoom
        y0 = self._drag_start[1] * self.zoom
        # current pointer position stored by _on_drag caller via event coords
        cx = self.canvas.canvasx(self.winfo_pointerx() - self.winfo_rootx()) if False else None
        # use last drag point tracked in _last updated below
        x1 = self._cur[0] * self.zoom
        y1 = self._cur[1] * self.zoom
        if self.tool == "line":
            self._preview_id = self.canvas.create_line(
                x0, y0, x1, y1, fill="#ffffff", width=2, tags="preview")
        elif self.tool == "ellipse":
            self._preview_id = self.canvas.create_oval(
                x0, y0, x1, y1, outline="#ffffff", width=2, tags="preview")
        else:
            self._preview_id = self.canvas.create_rectangle(
                x0, y0, x1, y1, outline="#ffffff", width=2, tags="preview")

    def _on_release(self, event):
        if self._drag_start is None:
            return
        x, y = self._to_image(event)
        x0, y0 = self._drag_start
        layer = self.layers[self.active]
        self.canvas.delete("preview")
        self._preview_id = None
        if self.tool in ("rect", "ellipse", "line"):
            self.push_history()
            d = ImageDraw.Draw(layer.image, "RGBA")
            col = hex_to_rgba(self.fg_color,
                              self.brush_opacity.get() * 255 // 100)
            w = max(1, self.brush_size.get() // 3)
            box = [min(x0, x), min(y0, y), max(x0, x), max(y0, y)]
            if self.tool == "rect":
                d.rectangle(box, outline=col, width=w)
            elif self.tool == "ellipse":
                d.ellipse(box, outline=col, width=w)
            else:
                d.line([x0, y0, x, y], fill=col, width=w, joint="curve")
            self.refresh_canvas()
        elif self.tool == "crop":
            box = (int(min(x0, x)), int(min(y0, y)),
                   int(max(x0, x)), int(max(y0, y)))
            if box[2] - box[0] > 4 and box[3] - box[1] > 4:
                self.push_history()
                for l in self.layers:
                    l.image = l.image.crop(box)
                self.doc_w = box[2] - box[0]
                self.doc_h = box[3] - box[1]
                self.refresh_all()
                self.zoom_fit()
        self._drag_start = None
        self._last = None

    def _place_text(self, x, y):
        win = tk.Toplevel(self)
        win.title("Add Text")
        win.configure(bg=C_PANEL)
        win.geometry("340x210")
        tk.Label(win, text="Text:", bg=C_PANEL, fg=C_TEXT).pack(anchor="w", padx=10, pady=(10, 0))
        entry = tk.Entry(win, bg=C_PANEL2, fg=C_TEXT, insertbackground=C_TEXT)
        entry.pack(fill="x", padx=10)
        entry.focus_set()
        tk.Label(win, text="Size:", bg=C_PANEL, fg=C_TEXT).pack(anchor="w", padx=10, pady=(8, 0))
        size_var = tk.IntVar(value=48)
        tk.Scale(win, from_=8, to=300, orient="horizontal", variable=size_var,
                 bg=C_PANEL, fg=C_TEXT, highlightthickness=0,
                 troughcolor=C_PANEL2).pack(fill="x", padx=10)
        fonts = self._available_fonts()
        tk.Label(win, text="Font:", bg=C_PANEL, fg=C_TEXT).pack(anchor="w", padx=10, pady=(8, 0))
        font_var = tk.StringVar(value=fonts[0][0] if fonts else "Default")
        if fonts:
            ttk.Combobox(win, textvariable=font_var,
                         values=[f[0] for f in fonts],
                         state="readonly").pack(fill="x", padx=10)
        font_map = dict(fonts)

        def ok():
            text = entry.get()
            if text:
                self.push_history()
                layer = self.layers[self.active]
                d = ImageDraw.Draw(layer.image, "RGBA")
                font = self._load_font(font_map.get(font_var.get()),
                                       size_var.get())
                d.text((x, y), text,
                       fill=hex_to_rgba(self.fg_color,
                                        self.brush_opacity.get() * 255 // 100),
                       font=font)
                self.refresh_canvas()
            win.destroy()

        self._mk_button(win, "Add Text", ok, width=12).pack(pady=10)

    def _available_fonts(self):
        fonts = [("Default", None)]
        if ASSET_DIR:
            fdir = os.path.join(ASSET_DIR, "fonts")
            if os.path.isdir(fdir):
                for f in sorted(os.listdir(fdir)):
                    if f.lower().endswith((".ttf", ".otf")):
                        fonts.append((os.path.splitext(f)[0],
                                      os.path.join(fdir, f)))
        return fonts

    def _load_font(self, path, size):
        if path:
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
        try:
            return ImageFont.truetype("DejaVuSans.ttf", size)
        except Exception:
            return ImageFont.load_default()

    # --------------------------------------------------------------- layers --
    def _refresh_layer_list(self):
        self.layer_list.delete(0, "end")
        for i, layer in enumerate(self.layers):
            mark = "" if layer.visible else " (hidden)"
            self.layer_list.insert(0, f"{layer.name}{mark}")
        idx = len(self.layers) - 1 - self.active
        if 0 <= idx < len(self.layers):
            self.layer_list.selection_set(idx)
        self.layer_opacity.set(self.layers[self.active].opacity)

    def _on_layer_select(self, _event):
        sel = self.layer_list.curselection()
        if sel:
            self.active = len(self.layers) - 1 - sel[0]
            self.layer_opacity.set(self.layers[self.active].opacity)
            self._adj_base = None

    def _on_layer_opacity(self, val):
        if self.layers:
            self.layers[self.active].opacity = int(float(val))
            self.refresh_canvas()

    def add_layer(self):
        self.push_history()
        img = Image.new("RGBA", (self.doc_w, self.doc_h), (0, 0, 0, 0))
        self.layers.append(Layer(f"Layer {len(self.layers)}", img))
        self.active = len(self.layers) - 1
        self.refresh_all()

    def duplicate_layer(self):
        self.push_history()
        src = self.layers[self.active]
        self.layers.insert(self.active + 1,
                           Layer(src.name + " copy", src.image.copy(),
                                 src.opacity, src.visible))
        self.active += 1
        self.refresh_all()

    def delete_layer(self):
        if len(self.layers) <= 1:
            messagebox.showinfo(APP_NAME, "Cannot delete the only layer.")
            return
        self.push_history()
        del self.layers[self.active]
        self.active = max(0, self.active - 1)
        self.refresh_all()

    def toggle_layer_visible(self):
        layer = self.layers[self.active]
        layer.visible = not layer.visible
        self._refresh_layer_list()
        self.refresh_canvas()

    # -------------------------------------------------- image ops / filters --
    def _filter_defs(self):
        return [
            ("Grayscale", lambda im: ImageOps.grayscale(im).convert("RGBA")),
            ("Sepia", self._sepia),
            ("Invert", lambda im: ImageOps.invert(im.convert("RGB")).convert("RGBA")),
            ("Blur", lambda im: im.filter(ImageFilter.GaussianBlur(3))),
            ("Sharpen", lambda im: im.filter(ImageFilter.SHARPEN)),
            ("Emboss", lambda im: im.convert("RGB").filter(ImageFilter.EMBOSS).convert("RGBA")),
            ("Edge Enhance", lambda im: im.filter(ImageFilter.EDGE_ENHANCE_MORE)),
            ("Smooth", lambda im: im.filter(ImageFilter.SMOOTH_MORE)),
            ("Detail", lambda im: im.filter(ImageFilter.DETAIL)),
            ("Contour", lambda im: im.convert("RGB").filter(ImageFilter.CONTOUR).convert("RGBA")),
        ]

    def _sepia(self, im):
        gray = ImageOps.grayscale(im)
        sep = ImageOps.colorize(gray, black="#1a0f00", mid="#8a5a28",
                                white="#ffe9c4")
        out = sep.convert("RGBA")
        out.putalpha(im.getchannel("A"))
        return out

    def apply_filter(self, fn, label):
        self.push_history()
        layer = self.layers[self.active]
        layer.image = fn(layer.image)
        self.refresh_canvas()

    def apply_op(self, fn, label):
        self.push_history()
        layer = self.layers[self.active]
        rgb = layer.image.convert("RGB")
        out = fn(rgb).convert("RGBA")
        out.putalpha(layer.image.getchannel("A"))
        layer.image = out
        self.refresh_canvas()

    def _load_presets(self):
        presets = {
            "Warm Sunset": {"brightness": 110, "contrast": 108, "saturation": 135, "sharpness": 110},
            "Cool Blue": {"brightness": 102, "contrast": 112, "saturation": 85, "sharpness": 105},
            "Vivid Pop": {"brightness": 105, "contrast": 120, "saturation": 160, "sharpness": 130},
            "Soft Matte": {"brightness": 112, "contrast": 88, "saturation": 82, "sharpness": 95},
            "Mono Drama": {"brightness": 100, "contrast": 135, "saturation": 0, "sharpness": 120},
        }
        if ASSET_DIR:
            pdir = os.path.join(ASSET_DIR, "presets")
            if os.path.isdir(pdir):
                for f in sorted(os.listdir(pdir)):
                    if f.endswith(".json"):
                        try:
                            with open(os.path.join(pdir, f)) as fh:
                                data = json.load(fh)
                            name = data.pop("name", os.path.splitext(f)[0])
                            presets[name] = data
                        except Exception:
                            pass
        return presets

    def apply_preset(self, params, name):
        self.push_history()
        img = self.layers[self.active].image
        img = ImageEnhance.Brightness(img).enhance(params.get("brightness", 100) / 100)
        img = ImageEnhance.Contrast(img).enhance(params.get("contrast", 100) / 100)
        img = ImageEnhance.Color(img).enhance(params.get("saturation", 100) / 100)
        img = ImageEnhance.Sharpness(img).enhance(params.get("sharpness", 100) / 100)
        self.layers[self.active].image = img
        self.refresh_canvas()

    def rotate(self, angle):
        self.push_history()
        method = Image.ROTATE_90 if angle == -90 else Image.ROTATE_270
        if angle == 90:
            method = Image.ROTATE_270
        elif angle == -90:
            method = Image.ROTATE_90
        for l in self.layers:
            l.image = l.image.transpose(method)
        self.doc_w, self.doc_h = self.doc_h, self.doc_w
        self.refresh_all()
        self.zoom_fit()

    def flip_h(self):
        self.push_history()
        for l in self.layers:
            l.image = l.image.transpose(Image.FLIP_LEFT_RIGHT)
        self.refresh_canvas()

    def flip_v(self):
        self.push_history()
        for l in self.layers:
            l.image = l.image.transpose(Image.FLIP_TOP_BOTTOM)
        self.refresh_canvas()

    # --------------------------------------------------------------- assets --
    def _asset_files(self, category):
        if not ASSET_DIR:
            return []
        d = os.path.join(ASSET_DIR, category)
        if not os.path.isdir(d):
            return []
        return [os.path.join(d, f) for f in sorted(os.listdir(d))
                if f.lower().endswith((".png", ".jpg", ".jpeg", ".bmp"))]

    def open_sample_photo(self):
        files = self._asset_files("photos")
        if files:
            self.open_image(files[0])

    def insert_asset(self, category):
        files = self._asset_files(category)
        if not files:
            return
        path = filedialog.askopenfilename(
            title="Choose asset", initialdir=os.path.join(ASSET_DIR, category),
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp")])
        if not path:
            return
        self.add_image_as_layer(path)

    def add_image_as_layer(self, path):
        im = Image.open(path).convert("RGBA")
        im.thumbnail((self.doc_w, self.doc_h))
        layer_img = Image.new("RGBA", (self.doc_w, self.doc_h), (0, 0, 0, 0))
        layer_img.paste(im, ((self.doc_w - im.width) // 2,
                             (self.doc_h - im.height) // 2))
        self.push_history()
        self.layers.append(Layer(os.path.basename(path), layer_img))
        self.active = len(self.layers) - 1
        self.refresh_all()

    def open_asset_library(self):
        win = tk.Toplevel(self)
        win.title("Asset Library - Porag Photo")
        win.configure(bg=C_PANEL)
        win.geometry("560x440")
        tk.Label(win, text="Built-in asset library (all free):",
                 bg=C_PANEL, fg=C_TEXT,
                 font=("DejaVu Sans", 10, "bold")).pack(anchor="w", padx=10, pady=8)
        cats = ["photos", "textures", "overlays", "backgrounds"]
        cat_var = tk.StringVar(value="photos")
        row = tk.Frame(win, bg=C_PANEL)
        row.pack(fill="x", padx=10)
        for c in cats:
            tk.Radiobutton(row, text=c.title(), variable=cat_var, value=c,
                           bg=C_PANEL, fg=C_TEXT, selectcolor=C_PANEL2,
                           activebackground=C_PANEL,
                           command=lambda: fill()).pack(side="left", padx=4)
        lb = tk.Listbox(win, bg=C_PANEL2, fg=C_TEXT, height=14,
                        selectbackground=C_ACCENT, highlightthickness=0, bd=0)
        lb.pack(fill="both", expand=True, padx=10, pady=6)
        state = {"files": []}

        def fill():
            state["files"] = self._asset_files(cat_var.get())
            lb.delete(0, "end")
            for f in state["files"]:
                size_mb = os.path.getsize(f) / (1024 * 1024)
                lb.insert("end", f"{os.path.basename(f)}   ({size_mb:.1f} MB)")

        def chosen():
            sel = lb.curselection()
            return state["files"][sel[0]] if sel else None

        btns = tk.Frame(win, bg=C_PANEL)
        btns.pack(fill="x", padx=10, pady=8)

        def open_new():
            p = chosen()
            if p:
                self.open_image(p)
                win.destroy()

        def add_layer():
            p = chosen()
            if p:
                self.add_image_as_layer(p)
                win.destroy()

        self._mk_button(btns, "Open as New Image", open_new, width=18).pack(side="left", padx=2)
        self._mk_button(btns, "Add as Layer", add_layer, width=14).pack(side="left", padx=2)
        self._mk_button(btns, "Close", win.destroy, width=8).pack(side="right", padx=2)
        fill()

    # -------------------------------------------------------------- dialogs --
    def dialog_new(self):
        win = tk.Toplevel(self)
        win.title("New Image")
        win.configure(bg=C_PANEL)
        win.geometry("300x240")
        tk.Label(win, text="Width (px):", bg=C_PANEL, fg=C_TEXT).pack(anchor="w", padx=12, pady=(12, 0))
        wv = tk.IntVar(value=1024)
        tk.Entry(win, textvariable=wv, bg=C_PANEL2, fg=C_TEXT,
                 insertbackground=C_TEXT).pack(fill="x", padx=12)
        tk.Label(win, text="Height (px):", bg=C_PANEL, fg=C_TEXT).pack(anchor="w", padx=12, pady=(8, 0))
        hv = tk.IntVar(value=768)
        tk.Entry(win, textvariable=hv, bg=C_PANEL2, fg=C_TEXT,
                 insertbackground=C_TEXT).pack(fill="x", padx=12)
        tk.Label(win, text="Background:", bg=C_PANEL, fg=C_TEXT).pack(anchor="w", padx=12, pady=(8, 0))
        bgv = tk.StringVar(value="#ffffff")
        ttk.Combobox(win, textvariable=bgv,
                     values=["#ffffff", "#000000", "#00000000"],
                     state="readonly").pack(fill="x", padx=12)

        def ok():
            w = max(1, min(12000, wv.get()))
            h = max(1, min(12000, hv.get()))
            bg = bgv.get()
            self.push_history()
            if bg == "#00000000":
                img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                self.doc_w, self.doc_h = w, h
                self.layers = [Layer("Background", img)]
                self.active = 0
                self.filename = None
                self.refresh_all()
                self.zoom_fit()
            else:
                self.new_document(w, h, bg, ask=False)
            win.destroy()

        self._mk_button(win, "Create", ok, width=10).pack(pady=12)

    def dialog_open(self):
        path = filedialog.askopenfilename(
            title="Open Image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp"),
                       ("All files", "*.*")])
        if path:
            self.open_image(path)

    def save(self):
        if self.filename:
            self.save_to(self.filename)
        else:
            self.dialog_save_as()

    def dialog_save_as(self):
        path = filedialog.asksaveasfilename(
            title="Save Image", defaultextension=".png",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"), ("BMP", "*.bmp")])
        if path:
            self.save_to(path)

    def dialog_resize(self):
        win = tk.Toplevel(self)
        win.title("Resize Image")
        win.configure(bg=C_PANEL)
        win.geometry("280x170")
        tk.Label(win, text="New width (px):", bg=C_PANEL, fg=C_TEXT).pack(anchor="w", padx=12, pady=(12, 0))
        wv = tk.IntVar(value=self.doc_w)
        tk.Entry(win, textvariable=wv, bg=C_PANEL2, fg=C_TEXT,
                 insertbackground=C_TEXT).pack(fill="x", padx=12)
        tk.Label(win, text="New height (px):", bg=C_PANEL, fg=C_TEXT).pack(anchor="w", padx=12, pady=(8, 0))
        hv = tk.IntVar(value=self.doc_h)
        tk.Entry(win, textvariable=hv, bg=C_PANEL2, fg=C_TEXT,
                 insertbackground=C_TEXT).pack(fill="x", padx=12)

        def ok():
            w = max(1, min(12000, wv.get()))
            h = max(1, min(12000, hv.get()))
            self.push_history()
            for l in self.layers:
                l.image = l.image.resize((w, h), Image.LANCZOS)
            self.doc_w, self.doc_h = w, h
            self.refresh_all()
            self.zoom_fit()
            win.destroy()

        self._mk_button(win, "Resize", ok, width=10).pack(pady=12)

    def about(self):
        messagebox.showinfo(
            "About Porag Photo",
            f"{APP_NAME} {APP_VERSION}\n\n"
            "A free, full-featured photo editor.\n"
            "Every feature is included - no premium locks.\n\n"
            "Developed by Porag Apps")


# track current pointer in image coords for shape previews
_orig_drag = PoragPhoto._on_drag
def _on_drag_tracked(self, event):
    self._cur = self._to_image(event)
    _orig_drag(self, event)
PoragPhoto._on_drag = _on_drag_tracked
PoragPhoto._cur = (0, 0)


def main():
    app = PoragPhoto()
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        app.open_image(sys.argv[1])
    app.mainloop()


if __name__ == "__main__":
    main()
