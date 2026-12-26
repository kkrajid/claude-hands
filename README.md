# Claude hands

Claude Code-ന് നിങ്ങളുടെ Linux കമ്പ്യൂട്ടറിലെ മൗസും കീബോർഡും ഉപയോഗിക്കാൻ കഴിവു നൽകുന്ന പ്ലഗിൻ. പറഞ്ഞാൽ മതി; ചെയ്യുന്നതെല്ലാം നിങ്ങൾക്ക് സ്ക്രീനിൽ കാണാം.

A Claude Code plugin that lets Claude use the mouse and keyboard on your Linux desktop. You ask in your own words and watch it work.

[Install](#install) · [Use](#use) · [Voice](#voice) · [Safety](#safety) · [Problems](#problems) · [Update and remove](#update-and-remove) · [What was tested](#tested) · [Contributing](CONTRIBUTING.md)

<a id="install"></a>
## ഇൻസ്റ്റാൾ / Install

**വേണ്ടത് / You need**

- Linux on a 64-bit PC (x86_64) or 64-bit ARM (aarch64). Windows and macOS are not supported.
- [Claude Code](https://code.claude.com/docs/en/setup), signed in with your own Claude account.
- `git`. Some desktops need a few more small programs; step 2 tells you which.

**1. പ്ലഗിൻ ചേർക്കുക / Add the plugin.** Run this in a terminal:

```bash
claude plugin marketplace add kkrajid/claude-hands && claude plugin install linux-hands@linux-hands
```

**2. ഒരുക്കുക / Set it up.** Open Claude Code and say:

> Set up linux hands on this computer.

Claude checks your desktop. If programs are missing, it gives you the command to install them. On GNOME it also adds a small extension: save your work, log out, log in, and open Claude Code again.

**3. അനുമതി കൊടുക്കുക / Allow it.** GNOME and KDE ask you the first time. On GNOME, turn on **Allow Remote Interaction**, keep **Remember this selection** ticked, and press **Share**. It asks up to three times: pointer, keyboard, and keyboard with clipboard. GNOME-ൽ **Share** നിങ്ങൾ തന്നെ അമർത്തണം; Claude അത് അമർത്തില്ല.

**4. പരീക്ഷിക്കുക / Try it.**

> Open the calculator and work out 7 times 6.

The plugin is called `linux-hands` because Claude Code keeps names that begin with "claude-" for Anthropic's own plugins.

If you already have the original `computer-use-linux` plugin, remove it, or Claude gets every tool twice:

```bash
claude plugin uninstall computer-use-linux@computer-use-linux
```

<a id="use"></a>
## ഉപയോഗം / How to use it

### ഓരോ തവണയും / Each time

1. Claude Code തുറക്കുക. / Open Claude Code: type `claude` in a terminal, or use the desktop app.
2. വേണ്ടത് സാധാരണ ഭാഷയിൽ പറയുക. / Say or type what you want in your own words, in Malayalam, English or another language Claude knows. If Claude does not use the desktop by itself, add "with linux hands".
3. Claude Code may ask whether it may use a tool. Read what it asks, then allow it or not.
4. സ്ക്രീനിൽ നോക്കുക. / Watch the screen, and keep your hands off the mouse while it works.
5. നിർത്താൻ മൗസ് അനക്കുക. / Move the mouse to stop it. To continue, say "go on".
6. When it is done, Claude answers in one short sentence.

### എന്തിനെല്ലാം ഉപയോഗിക്കാം / What you can use it for

| Use | മലയാളത്തിൽ | In English |
| --- | --- | --- |
| Open apps and sites | "കാൽക്കുലേറ്റർ തുറക്ക്" | "Open YouTube in Chrome" |
| Videos and music | "യൂട്യൂബിൽ ഒരു പാട്ട് വെക്ക്", "പോസ് ചെയ്യ്" | "Play the latest video of this channel" |
| Computer settings | "വോളിയം 30% ആക്ക്" | "Set the brightness to 70%" |
| Write text | "ഈ കുറിപ്പ് ടെക്സ്റ്റ് എഡിറ്ററിൽ എഴുത്" | "Write a shopping list in the text editor" |
| Search and read | "ഗൂഗിളിൽ നാലുകെട്ട് വീടിന്റെ പ്ലാൻ നോക്ക്" | "Look for flights to Kochi, but do not book" |
| Draw in Blender, step by step | "ബ്ലെൻഡറിൽ ഒരു മേശ വരയ്ക്ക്" | "Make a simple table in Blender" |
| Learn an app | "വാൾപേപ്പർ എവിടെയാ മാറ്റുന്നത്?" | "Show me where I change the wallpaper" |
| Help when hands or eyes are busy | "ഈ പേജ് താഴേക്ക് നീക്ക്" | "Scroll down and read me the main points" |

Work with many small steps, such as a whole house in Blender, takes a long time. Ask for one part at a time and look at each.

### കൂടുതൽ സൗകര്യങ്ങൾ / More features

**ഒരു ആപ്പിനുള്ള കുറിപ്പ് / A note for one app**

1. Say: "In Blender, always use metres."
2. Claude follows it whenever it works in Blender, and nowhere else.
3. To see or remove notes: "Show my notes", "Forget the Blender note".

**ഒരു പണി ഓർത്തുവയ്ക്കൽ / A saved task**

1. Say: "Open my mail and the calendar, and remember this as morning mail."
2. Claude does it once and saves the steps if they all worked.
3. Next time, say only: "Morning mail."
4. "List my saved tasks" and "Delete morning mail" also work. If an app has changed a lot, save the task again.

**സ്ക്രീനിൽ കാണിച്ചുതരൽ / Pointing (GNOME only)**

1. Ask: "Where do I turn on Bluetooth?"
2. Claude draws a circle, an arrow or a label there. It does not click, and the drawing goes away by itself.

<a id="voice"></a>
### ശബ്ദം / Voice

ഈ പ്ലഗിന് സ്വന്തമായി ശബ്ദം ഇല്ല; Claude-ന്റെ ശബ്ദ സൗകര്യത്തെയാണ് ആശ്രയിക്കുന്നത്. ശബ്ദം ഇല്ലെങ്കിലും ടൈപ്പ് ചെയ്ത് എല്ലാം ഉപയോഗിക്കാം.

The plugin has no voice of its own. It depends on the voice features of Claude, and everything also works by typing.

| Voice | Where | What to know |
| --- | --- | --- |
| **[Voice call](https://code.claude.com/docs/en/desktop#talk-to-claude-in-a-voice-call)** | Claude desktop app, Code tab: press **Talk to Claude** | You talk and Claude answers aloud. Public beta, on Pro, Max, Ultra and Team plans. This is how the author uses it, in Malayalam. |
| **[Voice dictation](https://code.claude.com/docs/en/voice-dictation)** | Claude Code in a terminal: type `/voice`, then hold Space and speak | Your speech becomes text; the answer is written. Needs a claude.ai account. Malayalam is not on its list of languages, so it falls back to English. |

Both send your voice over the internet to be understood; neither works offline. Answer permission questions on the screen, not by voice.

If a video on your computer disturbs the microphone, say "Filter the computer's own sound out of my microphone". It needs PipeWire and changes the microphone for every app; "Turn the microphone filter off" undoes it.

### നിർത്തൽ / Stopping

**നിർത്താൻ മൗസ് അനക്കുക. / Move the mouse to stop it.** This does not work on Sway, labwc and similar desktops; press Esc in Claude Code there.

<a id="safety"></a>
## സുരക്ഷ / Safety

ഇൻസ്റ്റാൾ ചെയ്യുന്നതിനു മുമ്പ് ഇത് വായിക്കുക. / Read this before you install it.

- **Claude can see your screen and click and type in every app, as you.** Install it only if you accept that, and watch it work. GNOME and KDE ask you first; the other desktops do not ask at all.
- **സ്ക്രീനിലുള്ളത് Anthropic-ന് പോകും. / What is on the screen goes to Anthropic.** Screenshots and window texts become part of your Claude conversation. Close private things first.
- Claude can make mistakes, and a web page or a mail can contain text that tries to mislead it. Do not leave it alone with your bank, shop or work accounts.
- It is told to ask before it sends, buys, deletes or publishes something, and to leave passwords and codes to you. That is an instruction to Claude, not a lock.
- The tools refuse to click or type while a known system window asks for your password or permission, and they black out known password managers in screenshots. A password page inside a browser is not recognised.
- Notes and saved tasks are plain files on your computer, in `~/.config/claude-hands/`. Do not save a task that types a password.
- It comes without any warranty; see [LICENSE](LICENSE).

<a id="problems"></a>
## പ്രശ്നങ്ങൾ / Problems

| Problem | Do this |
| --- | --- |
| Claude does not know the tools | Close Claude Code and open it again; `/mcp` should list `computer-use-linux` as connected |
| "Something is missing", or no mouse or keyboard | Say "Set up linux hands on this computer" again |
| GNOME: windows are not found, or drawing does not work | Log out and in once; check that **Computer Use Linux** is on in the Extensions app |
| Nothing happens on the first click | Look for the permission window and answer it |
| It says that you moved the mouse | That is the stop working. Say "go on" |

For anything else, open an [issue](https://github.com/kkrajid/claude-hands/issues) with the name of your Linux and desktop. Do not post screenshots with private things in them.

<a id="update-and-remove"></a>
## പുതുക്കൽ, നീക്കം ചെയ്യൽ / Update and remove

Update, then open Claude Code again:

```bash
claude plugin marketplace update linux-hands && claude plugin update linux-hands@linux-hands
```

Remove:

```bash
claude plugin uninstall linux-hands@linux-hands
```

Desktop accessibility and the GNOME extension stay; turn off **Computer Use Linux** in the Extensions app. The remembered permission is in `~/.local/state/computer-use-linux/` and your notes and saved tasks are in `~/.config/claude-hands/`; delete these folders if you do not want them. If you used the old `hands-install.sh`, run `./remove-old-install.sh` from this repository.

<a id="tested"></a>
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
- `scripts/any_desktop_test.py` is the test, for a container. `scripts/headless_visual_test.py` and `scripts/headless_features_test.py` test GNOME in a hidden session.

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

A modified build of [computer-use-linux](https://github.com/agent-sh/computer-use-linux) v0.7.77 by Avi Fenesh, MIT licence (see LICENSE). The ideas for safety, notes, pointing and saved tasks come from [Freefall](https://github.com/walidboulanouar/freefall); no code was taken from it. This is not an official release, so please do not report its problems to that project. The licences of the included libraries are in [THIRD_PARTY_LICENSES.txt](plugins/linux-hands/THIRD_PARTY_LICENSES.txt).

This is an independent project. It is not made or endorsed by Anthropic.
