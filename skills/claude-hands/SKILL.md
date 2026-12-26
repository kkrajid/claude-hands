---
name: claude-hands
description: "Do what the user says on their own Linux desktop, fast and visibly: open apps (Chrome, Blender, any installed app), search YouTube or Google, click, type, scroll, switch tabs, move windows, and draw in Blender. Use for any spoken or typed request to do something on this computer, in Malayalam or English."
license: MIT
platforms: [linux]
---

# Claude hands

Turn one request into the fewest calls. Answer in the user's language, in a line or two.

## Pick the shortest route

| Request | Route |
| --- | --- |
| Open an app | `python3 <this skill>/hands.py open "blender"` |
| Open a site | `python3 <this skill>/hands.py web youtube.com --browser chrome` |
| Search YouTube or Google | `python3 <this skill>/hands.py youtube "words" --browser chrome` |
| Model or draw in Blender | Visibly, as below |
| Anything else in an app | The computer-use-linux tools, as below |

Do not click through a menu for something in the first three rows. If the app is already open, use `activate_window` instead of opening it again. When `hands.py` finds no app, say so and name the closest one from `hands.py find`; AutoCAD, for one, has no Linux version. Do not install anything unasked.

## Work inside an app

1. `get_app_state` for that one window with `interactive_only=true`, `tree_detail="minimal"`, `include_screenshot=false`. Add the screenshot only when the tree lacks what you need.
2. Put every step you can already foresee in one `run_batch`: clicks by `element_index`, then typing, then keys. End it with one `get_app_state` or `watch_screen` to check the result.
3. Click by `element_index`, not coordinates. Element clicks do not depend on where the app says the button is, and some GTK 4 apps report places several pixels off. For right-clicks and drags in those apps take the point from a screenshot. `drag` ignores the window and takes only full-screen capture pixels (`list_windows` bounds times the capture scale, plus the point in the window), so a window-relative point would grab something else.
4. After anything that takes time (a page, an app start, a render), use `watch_screen` instead of `sleep_ms` plus `screenshot`. It watches the screen, returns as soon as it is still again, and shows what changed and where. "nothing_changed" can mean that the change was over before watching began: look at the picture. Use `until="duration"` to follow a video or an animation.
5. A new page, dialog or tab makes old indices stale. Read the state again.

## Let the user watch

The user wants to see the work happen the way a person would do it. Use the real pointer and keyboard in the window they are looking at, with `delay_ms` 250 in `run_batch`, rather than changing things out of sight.

Do not build with scripts unless the user asks for that. In particular, do not use `execute_blender_code` to create or change objects. If a job cannot reasonably be done by hand, say why and ask before scripting it.

In Blender: click an empty spot of the viewport, `shift+a`, type the object's name, Enter; then type transforms such as `gx4`, `gz1`, `s0.2` or `rx45`, each followed by Enter. `shift+d` then `x-2.5` and Enter duplicates. For a colour, click the object, open the material list in the Material tab, type the name, Enter. Send a whole part in one `run_batch` and check it with one screenshot or `get_scene_info`, which only reads.

## Type

- App fields: `type_text` with the `element_index`. It is checked by reading the field back.
- Web pages in Firefox drop that kind of edit. Click the field, then call `type_text` with the window but no element, which uses the keyboard.
- Malayalam and other scripts that the keyboard layout lacks: add `paste_fallback=true`.
- Leave passwords, card numbers and one-time codes to the user.

## Check, then report

An `ok` result means the input was sent. Look at the state after the last step before you say it is done. If a step failed, change the route; do not repeat the same call more than once.

GNOME asks the user to press Share the first time each kind of input is used: pointer, keyboard, and keyboard with clipboard (for Malayalam paste). It remembers the answer when "Remember this selection" stays ticked. If a call reports that the remote desktop portal could not start, tell the user the window is waiting before you retry, and never press Share for them.

When the user moves the mouse during a call, the tool stops and says so. That is the user taking over: do not retry. Tell them where it stopped and wait until they ask to go on. A read-only look at the state is fine before you resume.

Ask before anything that sends, buys, deletes, publishes or changes settings, unless the user asked for exactly that.
