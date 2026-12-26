# Changelog

Changes to Claude hands. The history of the project it is built on is in
[docs/computer-use-linux-changelog.md](docs/computer-use-linux-changelog.md).

## Unreleased

- The activity overlay no longer announces screenshots. Clicks, typing and other actions are still shown.
- Claude is told which way to work in every app (text, waking the app, keyboard, then pictures), to group more steps, and to wait for the screen only after something that loads.

## 1.0.2 - 2026-12-26

- Claude is told to answer in the language the user is using, such as Malayalam or English.
- The README says which languages work.

## 1.0.1 - 2026-12-26

- Documentation in English only.

## 1.0.0 - 2026-12-26

First public version, built on computer-use-linux 0.7.77.

- A Claude Code plugin, `linux-hands`, with ready-made programs for x86_64 and ARM.
- The pointer visibly moves to what it clicks on GNOME, and work stops when the user moves the mouse (X11, GNOME, KDE).
- The mouse works on Sway and labwc without administrator rights.
- `watch_screen` follows the screen; `wait_still_ms` goes on as soon as it is still.
- No input while the system asks for a password or permission; known password managers are blacked out in screenshots.
- Notes per app, saved tasks, and drawing on the screen (GNOME).
