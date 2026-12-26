# Claude hands

Claude Code-ന് നിങ്ങളുടെ Linux കമ്പ്യൂട്ടറിലെ മൗസും കീബോർഡും ഉപയോഗിക്കാൻ കഴിവു നൽകുന്ന ടൂൾ.
Lets Claude Code use the mouse and keyboard on your Linux desktop, where you can watch it.

## അറിഞ്ഞിരിക്കുക / Know this first

- ഇത് ഇൻസ്റ്റാൾ ചെയ്താൽ Claude-ന് നിങ്ങളുടെ സ്ക്രീൻ കാണാനും എല്ലാ ആപ്പിലും ക്ലിക്ക് ചെയ്യാനും ടൈപ്പ് ചെയ്യാനും കഴിയും. GNOME ആദ്യ തവണ മാത്രം അനുമതി ചോദിക്കും, പിന്നെ അത് ഓർത്തുവയ്ക്കും.
- Once installed, Claude can see your screen and click and type in any app. GNOME asks the first time and then remembers your answer.
- നിർത്താൻ മൗസ് അനക്കുക. / Move the mouse to stop it.

## വേണ്ടത് / Requirements

- Linux x86_64, GNOME, Debian 13 / Ubuntu 24.04 or newer. Tested only on Debian 13 with GNOME 48 (Wayland).
- Claude Code, with your own Claude account.

## ഇൻസ്റ്റാൾ / Install

1. Run these in a terminal:

       claude plugin marketplace add agent-sh/computer-use-linux
       claude plugin install computer-use-linux@computer-use-linux

2. Get this repository and install it:

       git clone https://github.com/kkrajid/claude-hands.git
       cd claude-hands
       ./hands-install.sh

   The ready-made programs are in `bin/`, so nothing has to be compiled.

3. Save your work, log out, log in, and start Claude Code.
4. ആദ്യം GNOME ചോദിക്കുമ്പോൾ **Allow Remote Interaction** ഓണാക്കി **Share** അമർത്തുക; "Remember this selection" ടിക്ക് മാറ്റരുത്.
   The first time GNOME asks, turn on **Allow Remote Interaction**, keep "Remember this selection" ticked, and press **Share**. It asks up to three times: pointer, keyboard, and keyboard with clipboard.
5. Try: "Open the calculator and work out 7 times 6."

## നീക്കം ചെയ്യൽ / Remove

    ./hands-install.sh --remove

This goes back to the released plugin and forgets the GNOME permission. Desktop accessibility stays on.

## What this adds to computer-use-linux

- The pointer visibly glides to what it clicks, also for clicks that go through accessibility.
- It stops when you move the mouse. A drag that has begun finishes first.
- `watch_screen` follows the screen for a while, about 2 to 5 pictures a second, and returns when it is still again. It is not live video.
- A `claude-hands` skill with quick routes for apps, sites and searches.
- ചെയ്യുന്നതെല്ലാം സ്ക്രീനിൽ കാണാം, മറുപടി ഒറ്റ ചെറിയ വാചകത്തിൽ. / Claude is told to do everything visibly on the screen, not by hidden commands, and to answer in one short sentence.
- `skills/claude-hands/mic.sh on` lowers the computer's own sound in the microphone, for talking to Claude while a video plays; `mic.sh off` undoes it. It needs PipeWire, is off until you turn it on, and changes the microphone for every app. In one test the video came through at about a third of its level, so some of it can still be heard.

## Build it yourself

    cargo build --release --bins --locked
    rm -r bin && ./hands-install.sh

The original project's documentation is in [docs/computer-use-linux.md](docs/computer-use-linux.md).

## Credits

A modified build of [computer-use-linux](https://github.com/agent-sh/computer-use-linux) v0.7.77 by Avi Fenesh, MIT licence (see LICENSE). This is not an official release, so please do not report its problems to that project.
