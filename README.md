![RhythiaFinder](https://img.shields.io/badge/RhythiaFinder-by%20xdbu-6F7DF6?style=for-the-badge)
# 🎵 RhythiaFinder - Beatmap Manager & Downloader for Rhythia

Browse, inspect, listen to, download, organize, and clean your local Rhythia / Sound Space Plus beatmap library in one single Midnight Indigo desktop app.

This tool provides:

* 🔍 Instant local indexing of `.sspm` (v1 & v2), `.rhm`, `.zip` archives, and unpacked map directories
* 🌐 Live community beatmap discovery & automatic `.sspm` / `.rhm` installation directly into your Rhythia maps folder
* 🎧 Built-in audio preview player with seek bar, volume control, shuffle, repeat, and real-time spectrum visualizer
* 🛡️ Magic-byte & payload validation plus Zip-Slip path traversal protection on all downloads
* 🧹 Duplicate & corrupted beatmap scanner with one-click Windows Recycle Bin cleanup
* 🗂️ Custom playlists / collections (`Favorites`, `Practice`, `Quantum`, and user-created collections)
* 🌍 Instant live multi-language interface (`English`, `Français`, `Español`, `Deutsch`, `日本語`)
* 💻 Standalone Windows `.exe` support (no console window) and optional headless `--cli` diagnostics mode

> ℹ️ All beatmap scanning, parsing, audio extraction, validation, and duplicate checks run 100% locally on your files. Deleted maps are moved safely to the Windows Recycle Bin instead of permanent deletion.

## 🎬 Product Showcase (1080p · 60fps)

<video src="https://github.com/xdbu/RhythiaFinder/raw/main/docs/showcase.mp4" poster="docs/screenshots/beatmaps.png" controls muted playsinline width="100%"></video>

👉 **[Watch / Download Studio Showcase Video (`docs/showcase.mp4`)](docs/showcase.mp4)** — instant local search, Quantum filtering, pinned waveform inspector dock, live `rhythia.com` catalog, Recycle Bin cleaner & 5 live languages.

## 📸 Screenshots

### Beatmaps Library
![Beatmaps Library](docs/screenshots/beatmaps.png)

### Discover Catalog
![Discover Catalog](docs/screenshots/discover.png)

### Collections
![Collections](docs/screenshots/collections.png)

### Storage Cleaner
![Storage Cleaner](docs/screenshots/cleaner.png)

### Beatmap Inspector
![Beatmap Inspector](docs/screenshots/inspector.png)

### Inline Settings & Languages
![Settings](docs/screenshots/settings.png)

## 🚀 Features

* **Single-Window Design**: Settings, Advanced Filters, Beatmap Inspector, Download Manager, URL Importer, Collections actions, and confirmation prompts all live inline in one unified window.
* **Format Support**: Native parsing for Rhythia `.sspm` v1/v2 (`SS+m`), compressed `.rhm` / `.zip` packages, and loose folder maps (`Audio` / `Cover` / `Chart` JSON discovery + note BPM estimation).
* **Reliable Audio Playback**: Multi-container audio header sniffer (`.ogg`, `.mp3`, `.wav`, `.flac`, `.m4a`) with on-demand extraction fallback to QtMultimedia.
* **Smart Download Queue**: Concurrent downloads with pause, resume, retry, cancel, and configurable duplicate policies (`rename`, `overwrite`, `skip`).
* **Cached Indexing**: Fast incremental folder scans persisted to `.cache/` with extracted covers and audio previews.

## 📦 Requirements

If running from the pre-built **`RhythiaFinder.exe`**, no Python installation is required on Windows 10/11.

To run or build from source:

* Windows 10 / 11 (Python 3.11 recommended)
* `PySide6 >= 6.8.0`
* `pysspm-rhythia >= 2.1.0`
* `numpy >= 1.21.0`

Install dependencies with:

```bash
pip install -r requirements.txt
```

## 📥 Before you start

On first launch, **RhythiaFinder** automatically scans standard Sound Space Plus / Rhythia map directories (`%APPDATA%\SoundSpacePlus\maps` and local game paths) or falls back to `sample_maps/`.

You can change or auto-detect your active maps folder anytime directly inside the **Settings** tab without restarting.

If you want to populate `sample_maps/` locally for development or testing:

```bash
python scripts/gen_samples.py
```

## 📝 Usage

### Desktop App (Windows Executable)

Double-click `RhythiaFinder.exe` (or run `run_rhythia_finder.bat`).

### Run From Source

```bash
python rhythia_finder.py
```

### Build Executable (PyInstaller)

```bash
pip install pyinstaller
pyinstaller --noconfirm --clean RhythiaFinder.spec
```

The standalone executable will be generated in `dist/RhythiaFinder.exe`.

### CLI Diagnostics Mode

Scan a folder headlessly for corrupted files and duplicate groups:

```bash
python rhythia_finder.py --cli --path "C:\Path\To\Your\maps"
```

### Run Test Suite

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

## 📁 Structure

```text
RhythiaFinder/
├── assets/                   # Application icon, logo & UI artwork
├── csharp_bridge/            # Reference .NET SSPM binary parser project
├── docs/
│   ├── screenshots/          # UI preview images for documentation
│   └── showcase.mp4          # 1080p 60fps studio product presentation video
├── scripts/
│   └── gen_samples.py        # Sample .sspm generator for local testing
├── src/
│   ├── core/                 # Scanner, parser, cleaner, collections, player & downloaders
│   ├── ui/                   # PySide6 theme, icons, components & main window
│   └── utils/                # BPM detector, cache, i18n, paths & settings
├── tests/                    # Automated unit & UI integration tests
├── LICENSE
├── README.md
├── requirements.txt
├── RhythiaFinder.spec
├── rhythia_finder.py
└── run_rhythia_finder.bat
```

## ❤️ Credits

* **Author**: [xdbu](https://github.com/xdbu)
* **Libraries & Frameworks**: PySide6 / Qt 6, `pysspm-rhythia`, NumPy
* **Beatmap Ecosystem**: Rhythia / Sound Space Plus community repositories (`rhythia.com`)

## 💻 Vibecoded

Built and refined for the Rhythia community by **[xdbu](https://github.com/xdbu)** — combining fast native parsing, clean Midnight Indigo UI polish, and reliable one-click beatmap management.

## ✨ Contact

If you have any questions, suggestions, or feedback, feel free to reach out!

* GitHub: [https://github.com/xdbu](https://github.com/xdbu)
* Bio / Links: [https://guns.lol/9cu](https://guns.lol/9cu) &nbsp;|&nbsp; [https://heist.rip/0](https://heist.rip/0)
* Discord: **wdx0**

---

## ❤️ Donation

**LTC**

`LMvsjN9RkZSD3Da2QMuMizBx1NNn7s18Sj`

**BTC**

`bc1qyc6q4n4rmhcnajvsuztf9eurw7hz2fuskdm2hg`

**ETH**

`0x0974f67183C7e3C3FeE622B2EfE255090F83157b`

---

© 2026 xdbu. All rights reserved.
