# MTD

Floating overlay tool for Windows — quick screenshot, screen recording, notes, and settings, all behind one transparent dot that spreads its menu like magnets repelling.

Built with Electron + React + Framer Motion.

## Stack

- **Electron** — transparent always-on-top window, screen capture APIs
- **React** — UI
- **Framer Motion** — spring physics for the radial menu
- **Vite** — dev server and bundler

## Run

```bash
npm install
npm run dev
```

The dev script runs Vite and Electron together via `concurrently` + `wait-on`.

## Build

```bash
npm run build
```

## Features

- **Radial menu** with spring-physics expand/collapse, edge-aware so it always opens into the open part of whichever monitor it's on
- **Screenshot** — full-screen capture with auto-save and clipboard copy
- **Screen recording** — `MediaRecorder` over `desktopCapturer`, saved as webm; post-recording panel offers Play / Open folder / Delete
- **Notes** — quick scratchpad persisted to disk
- **Settings** — save path, auto-save / auto-copy toggles, folder picker
- **Mouse passthrough** — transparent areas of the dot's window click through to whatever is behind them
- **Multi-monitor** — drag the dot across displays; the menu re-fits each screen
- **Drag clamp** — the dot's center is always pinned inside some display so you can't lose it off-screen
- **Position persistence** — remembers where you left it
- **Global hotkey** — `Ctrl+Shift+M` hides/shows the dot

## Project layout

```
electron/        Main + preload (Node side)
src/             React app
  FloatingDot    Radial menu with spring physics
  panels/        Settings / Notes / Preview / Recording (each its own centered window)
```

## Hotkeys

- `Ctrl+Shift+M` — toggle dot visibility
- `Esc` (in any panel) — close that panel
