# Claude hands

Claude Code-ന് നിങ്ങളുടെ Linux കമ്പ്യൂട്ടറിലെ മൗസും കീബോർഡും ഉപയോഗിക്കാൻ കഴിവു നൽകുന്ന ടൂൾ.
Lets Claude Code use the mouse and keyboard on your Linux desktop, where you can watch it.

## അറിഞ്ഞിരിക്കുക / Know this first

- ഇത് ഇൻസ്റ്റാൾ ചെയ്താൽ Claude-ന് നിങ്ങളുടെ സ്ക്രീൻ കാണാനും എല്ലാ ആപ്പിലും ക്ലിക്ക് ചെയ്യാനും ടൈപ്പ് ചെയ്യാനും കഴിയും. GNOME, KDE എന്നിവ ആദ്യ തവണ അനുമതി ചോദിക്കും; മറ്റുള്ളവ ചോദിക്കില്ല.
- Once installed, Claude can see your screen and click and type in any app. GNOME and KDE ask you first; the other desktops do not ask at all.
- നിർത്താൻ മൗസ് അനക്കുക (Sway, labwc എന്നിവയിൽ ഇത് പ്രവർത്തിക്കില്ല). / Move the mouse to stop it. This does not work on Sway, labwc and similar desktops: they do not tell programs where the mouse is.

## വേണ്ടത് / Requirements

- Linux on a 64-bit PC (x86_64) or 64-bit ARM (aarch64). The programs need no particular distribution or version.
- Python 3 with GObject (`python3-gi`). X11 desktops also need `xdotool`, `wmctrl` and `xprop`; Sway-like desktops need `wtype` and `grim`. The installer tells you the command if something is missing.
- Claude Code, with your own Claude account.

## എവിടെയെല്ലാം പരീക്ഷിച്ചു / What was tested

Clicking, right-clicking, scrolling, dragging, typing, keys and screenshots:

| Desktop | Tested on | Stops when you move the mouse |
| --- | --- | --- |
| GNOME (Wayland) | a real computer, Debian 13 | yes |
| KDE Plasma 6 (Wayland) | virtual screen, Ubuntu 26.04 | yes |
| XFCE's window manager, Openbox (X11) | virtual screen, Debian 12 | yes |
| Sway | virtual screen, Debian 12 and Ubuntu 26.04 | **no** |
| labwc | virtual screen, Ubuntu 26.04 | **no** |
| Hyprland, niri, COSMIC, Cinnamon, MATE, GNOME or KDE on X11 | not tested; there is code for them | Hyprland and X11: should; others: no |

- The PC program was also started, without a desktop, on Fedora, Arch, openSUSE Leap 15.6, Alpine 3.20, Ubuntu 20.04 and Debian 12.
- The ARM program was only started in an emulator. It was not used on a real ARM desktop.
- KDE: typing takes about 2 seconds each time because it goes through the clipboard, and a new line at the end of the text is not the Enter key. In GTK 3 apps, delete selected text before typing over it.
- Windows and macOS are not supported.
- `scripts/any_desktop_test.py` is the test, for a container. `scripts/headless_visual_test.py` and `scripts/headless_features_test.py` test GNOME in a hidden session.

## ഇൻസ്റ്റാൾ / Install

It is a Claude Code plugin called **linux-hands**. (Claude Code keeps plugin names that begin with "claude-" for Anthropic.)

1. ടെർമിനലിൽ ഇത് ഓടിക്കുക / Run this in a terminal:

       claude plugin marketplace add kkrajid/claude-hands && claude plugin install linux-hands@linux-hands

2. Claude Code തുറന്ന് പറയുക / Open Claude Code and say: **"Set up linux hands on this computer."**
   Claude checks what your desktop needs and tells you. On GNOME it adds a small extension; save your work, then log out and in once.
3. ആദ്യം GNOME ചോദിക്കുമ്പോൾ **Allow Remote Interaction** ഓണാക്കി **Share** അമർത്തുക; "Remember this selection" ടിക്ക് മാറ്റരുത്.
   The first time GNOME asks, turn on **Allow Remote Interaction**, keep "Remember this selection" ticked, and press **Share**. It asks up to three times: pointer, keyboard, and keyboard with clipboard.
4. Try: "Open the calculator and work out 7 times 6."

The ready-made programs are in the plugin, so nothing has to be compiled. If you have the original `computer-use-linux` plugin, remove it first, or Claude gets every tool twice: `claude plugin uninstall computer-use-linux@computer-use-linux`. If you used the old `hands-install.sh`, run `./remove-old-install.sh` first.

New version: `claude plugin marketplace update linux-hands && claude plugin update linux-hands@linux-hands`.

## നീക്കം ചെയ്യൽ / Remove

    claude plugin uninstall linux-hands@linux-hands

Desktop accessibility and the GNOME extension "Computer Use Linux" stay; turn the extension off in the Extensions app. The remembered permission is in `~/.local/state/computer-use-linux/`; delete that folder to forget it.

## What this adds to computer-use-linux

- On GNOME, the pointer visibly glides to what it clicks, also for clicks that go through accessibility.
- It stops when you move the mouse, on the desktops marked above. A drag that has begun finishes first.
- The mouse works on Sway and labwc without administrator rights, and Enter and shortcuts reach GTK 3 apps there.
- `watch_screen` follows the screen for a while, about 2 to 5 pictures a second, and returns when it is still again. It is not live video.
- `wait_still_ms` in a batch goes on as soon as the screen is still, instead of waiting a fixed time.
- **സുരക്ഷ / Safety:** it refuses to click or type while the system asks you for a password or a permission, and it blacks out known password managers (KeePassXC, Bitwarden, 1Password, GNOME Secrets and others) in screenshots. Password pages inside a browser are not recognised. Where the desktop does not say where windows are (labwc), it takes no picture at all while a password manager is open.
- **കുറിപ്പുകൾ / Notes per app:** say "in Blender, always use metres" and Claude follows it in that app only. They are in `~/.config/claude-hands/notes.json`.
- **കാണിച്ചുതരൽ / Pointing:** ask "where is…" and it draws a circle, an arrow or a label on the screen without clicking. GNOME only.
- **ഓർത്തുവയ്ക്കൽ / Saved tasks:** say "remember this as morning mail", then only the name. The steps, with any text that was typed, are in `~/.config/claude-hands/routines.json`; do not save a task that types a password.
- A `hands` skill with quick routes for apps, sites and searches.
- ചെയ്യുന്നതെല്ലാം സ്ക്രീനിൽ കാണാം, മറുപടി ഒറ്റ ചെറിയ വാചകത്തിൽ. / Claude is told to do everything visibly on the screen, not by hidden commands, and to answer in one short sentence.
- `plugins/linux-hands/skills/hands/mic.sh on` lowers the computer's own sound in the microphone, for talking to Claude while a video plays; `mic.sh off` undoes it. It needs PipeWire, is off until you turn it on, and changes the microphone for every app. In one test the video came through at about a third of its level, so some of it can still be heard.

## Build it yourself

    cargo build --release --bins --locked
    cp target/release/computer-use-linux target/release/computer-use-linux-indicator target/release/computer-use-linux-cosmic plugins/linux-hands/programs/$(uname -m)/
    claude plugin marketplace add "$PWD" && claude plugin install linux-hands@linux-hands

The original project's documentation is in [docs/computer-use-linux.md](docs/computer-use-linux.md).

## Credits

A modified build of [computer-use-linux](https://github.com/agent-sh/computer-use-linux) v0.7.77 by Avi Fenesh, MIT licence (see LICENSE). The ideas for safety, notes, pointing and saved tasks come from [Freefall](https://github.com/walidboulanouar/freefall); no code was taken from it. This is not an official release, so please do not report its problems to that project.
