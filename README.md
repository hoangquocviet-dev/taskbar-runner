# Taskbar Runner

A lightweight, open-source **2D pixel-art platformer that lives directly on your Windows 10/11 Taskbar** — turning your real pinned and open apps (Chrome, VS Code, Zalo, Terminal, Explorer...) into interactive platforms, spring bounce pads, and bonus events in real time, complete with a **0ms Boss Key** for office breaks.

100% original pixel art & chiptune sound effects. Zero servers, zero telemetry, zero ads, MIT licensed.

---

## Features

- **Your Real Taskbar Apps = The Game Level:**
  - **Pinned Apps** → solid jumpable blocks right at their live screen coordinates.
  - **Running Apps** → cyan **Bounce Pads** that launch you higher to grab floating coins & coffee cups.
  - **Active Focused App** → golden **Home / Checkpoint** where your hero strolls and naps in *Chill Mode*.
  - **Unread Notifications (Zalo / Teams / Slack / Discord)** → triggers a **Ping Bonus!** with bonus coffee & a mini *Deadline* enemy to stomp.
  - **Live Layout Sync** → handles Windows 11 centered taskbar shifts and app open/close smoothly without glitching or covering your system clock.
- **Work-Safe Stealth Design:**
  - **100% Click-Through Overlay:** clicking Start, Chrome, VS Code, or System Tray icons passes straight through to Windows normally.
  - **0ms Boss Key (`Esc` in Play Mode, or `Ctrl + Shift + Space` anytime):** instantly vanishes the game, pauses simulation, mutes audio, and switches the tray icon to a neutral gray dot.
  - **Auto-Pause on Work:** starts in *Chill Mode* (zero key capture). In *Play Mode*, typing normal letters, pressing shortcuts (`Ctrl+C`, `Alt+Tab`), or switching apps automatically releases the keyboard back to your work.
  - **Auto-Hide on Fullscreen & Dim on Taskbar Previews:** stays completely out of the way during presentations, videos, or taskbar hover thumbnails.
  - **Muted by Default:** optional 8-bit chiptune SFX can be toggled from the system tray.
- **2 Selectable Original Heroes:** switch 1-click from the System Tray between **Pixel Cat** and **Pixel Dev**.

---

## Quick Start (Download `.exe`)

1. Go to [**Releases**](https://github.com/hoangquocviet-dev/taskbar-runner/releases/latest) and download **`TaskbarRunner.exe`**.
2. Double-click **`TaskbarRunner.exe`** — your hero appears right on your Windows Taskbar in *Chill Mode*.
3. Press **`Alt + G`** to start playing!

---

## Controls

| Key / Action | What It Does |
|---|---|
| **`Alt + G`** | Toggle **Play Mode** ↔ **Chill Mode** (also restores from Boss Hide) |
| **`←` / `→`** or **`A` / `D`** | Move left / right *(Play Mode only)* |
| **`Space` / `↑` / `W`** | Jump — tap for short hop, hold for high jump *(Play Mode only)* |
| **`Esc`** | **0ms Boss Key** instant hide *(Play Mode)* |
| **`Ctrl + Shift + Space`** | **Global 0ms Boss Key** instant hide *(works from any mode)* |
| **System Tray Icon** | Left-click to toggle Play/Chill; right-click to switch hero, toggle sound, stealth HUD, or quit |

---

## Run from Source (Developers)

Requirements: Windows 10/11, Python 3.11+

```bash
git clone https://github.com/hoangquocviet-dev/taskbar-runner.git
cd taskbar-runner
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python main.py
```

Run tests:

```bash
pytest -v
```

Build standalone `.exe`:

```bash
pyinstaller --noconfirm --clean TaskbarRunner.spec
```

---

## License

[MIT License](LICENSE) — free to use, modify, and share.
