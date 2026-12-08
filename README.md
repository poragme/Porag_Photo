# Porag Photo

A free, full-featured photo editor for Linux with a classic professional
dark interface: tools on the left, canvas in the center, layers and
adjustments on the right. **Every feature is included and works — there is
no premium version and nothing is locked.**

Developed by **Porag Apps**.

![Porag Photo main window](screenshots/01-main-ui.png)
![Porag Photo after a filter](screenshots/02-filter-applied.png)
![Porag Photo layers](screenshots/03-layers.png)

## Features

- **Tools:** Move, Brush, Pencil, Eraser, Fill Bucket, Eyedropper, Text
  (with bundled fonts), Rectangle, Ellipse, Line, Crop, Zoom
- **Layers:** add, duplicate, delete, hide/show, per-layer opacity —
  drawing and edits apply to the active layer
- **Adjustments:** Brightness, Contrast, Saturation and Sharpness sliders
  with live preview, plus Auto Contrast, Equalize, Posterize, Solarize
- **Filters:** Grayscale, Sepia, Invert, Blur, Sharpen, Emboss, Edge
  Enhance, Smooth, Detail, Contour — plus one-click filter **Presets**
  (Warm Sunset, Vivid Pop, Mono Drama, Golden Hour and more)
- **Image operations:** Resize, Rotate 90° left/right, Flip
  horizontal/vertical
- **Undo / Redo** history (25 steps)
- **Files:** open and save PNG, JPG and BMP; New-image dialog with size
  and background choices
- **Built-in asset library:** dozens of high-resolution sample photos,
  textures, overlays and backgrounds installed with the app — open them
  from the **Assets** menu or the Asset Library window
- Status bar with image size, zoom level and live cursor position

## Install (Debian / Ubuntu / Zorin)

Download `porag-photo_1.0.0_all.deb` from the
[Releases page](https://github.com/poragme/Porag_Photo/releases) and run:

```sh
sudo apt install ./porag-photo_1.0.0_all.deb
```

The package is a standalone bundle: it ships its own copy of Pillow and the
full asset library, so it is large (over 200 MB) but needs only Python 3
and Tkinter from the system (`python3`, `python3-tk`).

Then launch **Porag Photo** from your applications menu, or run:

```sh
porag-photo
```

## Run from source

```sh
python3 -m pip install Pillow   # if not already installed
python3 porag_photo.py
```

To rebuild the bundled asset library from scratch:

```sh
python3 tools/generate_assets.py
```

## Flatpak

A Flatpak manifest and AppStream metadata are prepared in the `flatpak/`
folder (`io.github.poragme.PoragPhoto`). Flathub publication requires
their manual review process.

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Porag Apps.
