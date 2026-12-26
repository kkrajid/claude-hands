//! The pointer for compositors with `zwlr_virtual_pointer_v1` (sway,
//! Hyprland, niri, river, labwc, Wayfire). They need no access to
//! `/dev/uinput` for it, so it takes over where that device cannot be opened.

use crate::abs_pointer::PointerEvents;
use crate::windowing::wayland_session::{self, bounded_sync, SyncState};
use anyhow::{Context, Result};
use evdev::{AbsoluteAxisCode, EventType, InputEvent, RelativeAxisCode};
use std::os::unix::net::UnixStream;
use std::time::{Duration, Instant};
use wayland_client::protocol::{wl_callback, wl_pointer, wl_registry};
use wayland_client::{Connection, Dispatch, EventQueue, QueueHandle};
use wayland_protocols_wlr::virtual_pointer::v1::client::{
    zwlr_virtual_pointer_manager_v1::ZwlrVirtualPointerManagerV1,
    zwlr_virtual_pointer_v1::ZwlrVirtualPointerV1,
};

const ACTION: &str = "wlroots virtual pointer";
const TIMEOUT: Duration = Duration::from_secs(2);
/// What one wheel notch is on the continuous axis, as libinput reports it.
const NOTCH: f64 = 15.0;

#[derive(Default)]
struct State {
    manager: Option<(u32, u32)>,
    synced: bool,
}

impl SyncState for State {
    fn synced(&mut self) -> &mut bool {
        &mut self.synced
    }
}

impl Dispatch<wl_callback::WlCallback, ()> for State {
    fn event(
        state: &mut Self,
        _: &wl_callback::WlCallback,
        event: wl_callback::Event,
        _: &(),
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
        if let wl_callback::Event::Done { .. } = event {
            state.synced = true;
        }
    }
}

impl Dispatch<wl_registry::WlRegistry, ()> for State {
    fn event(
        state: &mut Self,
        _: &wl_registry::WlRegistry,
        event: wl_registry::Event,
        _: &(),
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
        if let wl_registry::Event::Global {
            name,
            interface,
            version,
        } = event
        {
            if interface == "zwlr_virtual_pointer_manager_v1" {
                state.manager = Some((name, version.min(2)));
            }
        }
    }
}

wayland_client::delegate_noop!(State: ignore ZwlrVirtualPointerManagerV1);
wayland_client::delegate_noop!(State: ignore ZwlrVirtualPointerV1);

pub(crate) struct WlrPointer {
    conn: Connection,
    queue: EventQueue<State>,
    state: State,
    pointer: ZwlrVirtualPointerV1,
    /// The size its positions are measured against.
    extent: (u32, u32),
    started: Instant,
}

impl WlrPointer {
    /// `extent` is the whole output layout in the caller's pixels.
    pub(crate) fn create(extent: (u32, u32)) -> Result<Self> {
        let deadline = Instant::now() + TIMEOUT;
        let path = wayland_session::display_path().context("no Wayland display")?;
        let socket = UnixStream::from(
            wayland_session::connect_nonblocking(&path)
                .with_context(|| format!("could not connect to {}", path.display()))?,
        );
        let conn = Connection::from_socket(socket).context("no Wayland display")?;
        let mut queue = conn.new_event_queue::<State>();
        let mut state = State::default();
        let qh = queue.handle();
        let registry = conn.display().get_registry(&qh, ());
        bounded_sync(&conn, &mut queue, &mut state, deadline, ACTION)?;
        let (name, version) = state
            .manager
            .context("the compositor does not offer zwlr_virtual_pointer_manager_v1")?;
        let manager: ZwlrVirtualPointerManagerV1 = registry.bind(name, version, &qh, ());
        // No seat: the compositor uses its own, the one the user has.
        let pointer = manager.create_virtual_pointer(None, &qh, ());
        manager.destroy();
        bounded_sync(&conn, &mut queue, &mut state, deadline, ACTION)?;
        Ok(Self {
            conn,
            queue,
            state,
            pointer,
            extent,
            started: Instant::now(),
        })
    }
}

/// What one batch of device events asks for.
#[derive(Debug, Default, PartialEq)]
struct Frame {
    position: (Option<i32>, Option<i32>),
    buttons: Vec<(u16, bool)>,
    /// Horizontal and vertical notches in Wayland's signs: right and down
    /// are positive.
    wheel: (i32, i32),
}

impl Frame {
    fn read(events: &[InputEvent]) -> Self {
        let mut frame = Self::default();
        for event in events {
            let (kind, code, value) = (event.event_type(), event.code(), event.value());
            if kind == EventType::ABSOLUTE && code == AbsoluteAxisCode::ABS_X.0 {
                frame.position.0 = Some(value);
            } else if kind == EventType::ABSOLUTE && code == AbsoluteAxisCode::ABS_Y.0 {
                frame.position.1 = Some(value);
            } else if kind == EventType::KEY {
                frame.buttons.push((code, value != 0));
            } else if kind == EventType::RELATIVE && code == RelativeAxisCode::REL_HWHEEL.0 {
                frame.wheel.0 += value;
            } else if kind == EventType::RELATIVE && code == RelativeAxisCode::REL_WHEEL.0 {
                // The kernel counts up as positive, Wayland down.
                frame.wheel.1 -= value;
            }
        }
        frame
    }
}

impl PointerEvents for WlrPointer {
    fn emit(&mut self, events: &[InputEvent]) -> std::io::Result<()> {
        let time = self.started.elapsed().as_millis() as u32;
        let frame = Frame::read(events);
        if let (Some(x), Some(y)) = frame.position {
            let (width, height) = self.extent;
            self.pointer
                .motion_absolute(time, x.max(0) as u32, y.max(0) as u32, width, height);
        }
        for (code, pressed) in frame.buttons {
            let state = if pressed {
                wl_pointer::ButtonState::Pressed
            } else {
                wl_pointer::ButtonState::Released
            };
            self.pointer.button(time, u32::from(code), state);
        }
        for (axis, steps) in [
            (wl_pointer::Axis::HorizontalScroll, frame.wheel.0),
            (wl_pointer::Axis::VerticalScroll, frame.wheel.1),
        ] {
            if steps != 0 {
                self.pointer.axis_source(wl_pointer::AxisSource::Wheel);
                self.pointer
                    .axis_discrete(time, axis, f64::from(steps) * NOTCH, steps);
            }
        }
        self.pointer.frame();
        bounded_sync(
            &self.conn,
            &mut self.queue,
            &mut self.state,
            Instant::now() + TIMEOUT,
            ACTION,
        )
        .map_err(|error| std::io::Error::other(format!("{error:#}")))
    }
}

impl Drop for WlrPointer {
    fn drop(&mut self) {
        self.pointer.destroy();
        let _ = self.queue.flush();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_wheel_turned_up_scrolls_up() {
        let frame = Frame::read(&[
            InputEvent::new(EventType::RELATIVE.0, RelativeAxisCode::REL_HWHEEL.0, 2),
            InputEvent::new(EventType::RELATIVE.0, RelativeAxisCode::REL_WHEEL.0, 3),
        ]);
        assert_eq!(frame.wheel, (2, -3));
        assert_eq!(frame.position, (None, None));
    }

    #[test]
    fn a_move_and_a_press_are_read() {
        let frame = Frame::read(&[
            InputEvent::new(EventType::ABSOLUTE.0, AbsoluteAxisCode::ABS_X.0, 7),
            InputEvent::new(EventType::ABSOLUTE.0, AbsoluteAxisCode::ABS_Y.0, 9),
            InputEvent::new(EventType::KEY.0, 0x110, 1),
        ]);
        assert_eq!(frame.position, (Some(7), Some(9)));
        assert_eq!(frame.buttons, [(0x110, true)]);
    }
}
