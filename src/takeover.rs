//! Stops the agent's input when the user moves the pointer.
//!
//! While an input tool runs, the pointer position is polled where the desktop
//! tells it: the X server, the GNOME Shell extension, Hyprland or KWin. Other
//! Wayland compositors do not tell it, so there the user's move goes unseen.
//! A move the tool did not make itself means the user
//! wants the desktop back: input not yet sent is refused, and the result says
//! so. Input already on its way finishes, so no key or button stays down.

use anyhow::{bail, Result};
use std::future::Future;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::Mutex;
use std::time::{Duration, Instant};

const DISABLE_ENV: &str = "COMPUTER_USE_LINUX_USER_TAKEOVER";
const POLL: Duration = Duration::from_millis(50);
/// How long after a move of its own the tool may still see the pointer change.
const SETTLE: Duration = Duration::from_millis(150);
/// Logical pixels: more than a bumped desk or a resting finger.
const THRESHOLD: f64 = 24.0;

pub(crate) const MESSAGE: &str = "Stopped: the user moved the mouse, so no further input was sent. Steps before this one were already done. Do not retry or continue on your own: tell the user where it stopped and wait until they ask to go on.";

static WATCHING: AtomicBool = AtomicBool::new(false);
static MOVED: AtomicBool = AtomicBool::new(false);
static REFUSED: AtomicBool = AtomicBool::new(false);
static OWN_MOVES: AtomicUsize = AtomicUsize::new(0);
/// How many moves of its own the tool has begun.
static BEGUN: AtomicUsize = AtomicUsize::new(0);
static SETTLED_AT: Mutex<Option<Instant>> = Mutex::new(None);

/// Held while the tool moves the pointer, or while a portal dialog needs the
/// user's own pointer.
pub(crate) struct OwnMove(());

pub(crate) fn own_move() -> OwnMove {
    OWN_MOVES.fetch_add(1, Ordering::SeqCst);
    BEGUN.fetch_add(1, Ordering::SeqCst);
    OwnMove(())
}

impl Drop for OwnMove {
    fn drop(&mut self) {
        if let Ok(mut settled) = SETTLED_AT.lock() {
            *settled = Some(Instant::now() + SETTLE);
        }
        OWN_MOVES.fetch_sub(1, Ordering::SeqCst);
    }
}

fn own_move_in_flight() -> bool {
    OWN_MOVES.load(Ordering::SeqCst) > 0
        || SETTLED_AT
            .lock()
            .is_ok_and(|settled| settled.is_some_and(|at| Instant::now() < at))
}

/// Refuses input once the user has moved the pointer during this call.
pub(crate) fn check() -> Result<()> {
    if MOVED.load(Ordering::SeqCst) {
        REFUSED.store(true, Ordering::SeqCst);
        bail!(MESSAGE);
    }
    Ok(())
}

/// Sleeps, or returns early once the user has moved the pointer.
pub(crate) async fn sleep(duration: Duration) {
    let end = Instant::now() + duration;
    loop {
        let left = end.saturating_duration_since(Instant::now());
        if left.is_zero() || MOVED.load(Ordering::SeqCst) {
            return;
        }
        tokio::time::sleep(left.min(POLL)).await;
    }
}

/// Follows the pointer and reports the first move that is not the tool's.
#[derive(Default)]
struct Tracker {
    resting: Option<(i32, i32)>,
}

impl Tracker {
    fn user_moved(&mut self, at: (i32, i32), own_move: bool) -> bool {
        if own_move {
            self.resting = None;
            return false;
        }
        let from = *self.resting.get_or_insert(at);
        f64::from(at.0 - from.0).hypot(f64::from(at.1 - from.1)) > THRESHOLD
    }
}

pub(crate) fn sends_input(tool: &str) -> bool {
    matches!(
        tool,
        "click"
            | "type_text"
            | "press_key"
            | "scroll"
            | "drag"
            | "perform_action"
            | "set_value"
            | "run_batch"
            | "js"
            | "saved_task"
    )
}

enum PointerSource {
    X11,
    Gnome(zbus::Proxy<'static>),
    Hyprland,
    Kwin,
}

impl PointerSource {
    async fn find() -> Result<Self> {
        if crate::x11_display::is_native_x11_session() {
            return Ok(Self::X11);
        }
        if crate::indicator::is_gnome_session() {
            let connection = zbus::Connection::session().await?;
            return Ok(Self::Gnome(
                crate::windowing::backends::gnome::verified_extension_proxy(&connection).await?,
            ));
        }
        let desktop = std::env::var("XDG_CURRENT_DESKTOP").unwrap_or_default();
        let is = |name: &str| {
            desktop
                .split(':')
                .any(|part| part.eq_ignore_ascii_case(name))
        };
        if is("hyprland") {
            Ok(Self::Hyprland)
        } else if is("kde") {
            Ok(Self::Kwin)
        } else {
            bail!("this desktop does not tell where the pointer is")
        }
    }

    async fn position(&self) -> Result<(i32, i32)> {
        match self {
            Self::X11 => {
                crate::x11_display::with_x11_display(
                    crate::x11_display::X11_QUERY_TIMEOUT,
                    |display| display.pointer_position(),
                )
                .await?
            }
            Self::Gnome(proxy) => Ok(proxy.call("GetPointer", &()).await?),
            Self::Hyprland => crate::windowing::backends::hyprland::pointer_position().await,
            Self::Kwin => crate::windowing::backends::kwin::pointer_position().await,
        }
    }

    /// KWin answers only through a script loaded for each question.
    fn poll(&self) -> Duration {
        match self {
            Self::Kwin => POLL * 4,
            _ => POLL,
        }
    }
}

async fn watch_pointer() -> Result<()> {
    let source = PointerSource::find().await?;
    let mut tracker = Tracker::default();
    let mut seen = BEGUN.load(Ordering::SeqCst);
    loop {
        let before = own_move_in_flight();
        let at = source.position().await?;
        // Between two readings, a whole move of the tool's own can come and
        // go where the desktop is slow to answer.
        let begun = BEGUN.load(Ordering::SeqCst);
        let own = before || own_move_in_flight() || begun != seen;
        seen = begun;
        if tracker.user_moved(at, own) {
            MOVED.store(true, Ordering::SeqCst);
            return Ok(());
        }
        tokio::time::sleep(source.poll()).await;
    }
}

struct Watch;

impl Drop for Watch {
    fn drop(&mut self) {
        MOVED.store(false, Ordering::SeqCst);
        REFUSED.store(false, Ordering::SeqCst);
        WATCHING.store(false, Ordering::SeqCst);
    }
}

/// Runs one tool call. The flag says whether input was refused because the
/// user moved the pointer.
pub(crate) async fn guard<F: Future>(tool: &str, call: F) -> (F::Output, bool) {
    if !sends_input(tool)
        || std::env::var(DISABLE_ENV).is_ok_and(|value| value.trim() == "0")
        || WATCHING.swap(true, Ordering::SeqCst)
    {
        return (call.await, false);
    }
    let _watch = Watch;
    tokio::pin!(call);
    // A desktop that does not tell the pointer ends the watch, not the call.
    let output = tokio::select! {
        output = &mut call => output,
        _ = watch_pointer() => call.await,
    };
    (output, REFUSED.load(Ordering::SeqCst))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_move_the_tool_did_not_make_counts() {
        let mut tracker = Tracker::default();
        assert!(!tracker.user_moved((100, 100), false));
        assert!(!tracker.user_moved((110, 110), false), "a small bump");
        assert!(!tracker.user_moved((900, 500), true), "the tool's own move");
        assert!(!tracker.user_moved((900, 500), false), "its new place");
        assert!(tracker.user_moved((900, 540), false), "the user");
    }

    #[test]
    fn slow_moves_add_up() {
        let mut tracker = Tracker::default();
        let moved = (0..10).any(|step| tracker.user_moved((step * 5, 0), false));
        assert!(moved);
    }

    #[test]
    fn reading_tools_are_not_watched() {
        for tool in ["get_app_state", "screenshot", "list_windows"] {
            assert!(!sends_input(tool));
        }
        assert!(sends_input("run_batch"));
    }
}
