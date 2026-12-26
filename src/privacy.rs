//! What the agent keeps away from: the system's permission windows, which are
//! the user's to answer, and the contents of password managers.

use crate::screenshot_impl::RawScreenshotCapture;
use crate::windowing::{WindowBounds, WindowInfo};
use anyhow::{bail, Context, Result};
use std::io::Cursor;

/// Password managers, by the last part of their app id or window class.
const PASSWORD_APPS: [&str; 20] = [
    "1password",
    "bitwarden",
    "keepassxc",
    "keepass",
    "keepass2",
    "keepassx",
    "secrets",
    "seahorse",
    "kwalletmanager5",
    "kwalletmanager",
    "enpass",
    "dashlane",
    "lastpass",
    "protonpass",
    "proton pass",
    "proton-pass",
    "nordpass",
    "buttercup",
    "passwordsafe",
    "authenticator",
];

/// Programs that ask for passwords or permissions and do nothing else.
const PROMPT_APPS: [&str; 13] = [
    "polkit-gnome-authentication-agent-1",
    "polkit-kde-authentication-agent-1",
    "polkit-mate-authentication-agent-1",
    "lxqt-policykit-agent",
    "lxpolkit",
    "xfce-polkit",
    "hyprpolkitagent",
    "gcr-prompter",
    "gcr4-ssh-askpass",
    "pinentry",
    "pinentry-gtk-2",
    "pinentry-gnome3",
    "pinentry-qt",
];

/// Desktop portals ask for permissions and also show file dialogs.
const PORTAL_APPS: [&str; 7] = [
    "org.freedesktop.impl.portal.desktop.kde",
    "org.freedesktop.impl.portal.desktop.gnome",
    "org.freedesktop.impl.portal.desktop.gtk",
    "xdg-desktop-portal-kde",
    "xdg-desktop-portal-gnome",
    "xdg-desktop-portal-gtk",
    "xdg-desktop-portal-cosmic",
];

/// The names a window goes by, in lower case and without `.desktop`.
fn names(window: &WindowInfo) -> impl Iterator<Item = String> + '_ {
    [&window.app_id, &window.wm_class]
        .into_iter()
        .flatten()
        .map(|name| {
            let name = name.trim().to_ascii_lowercase();
            name.strip_suffix(".desktop")
                .map_or(name.clone(), ToString::to_string)
        })
}

fn is_one_of(window: &WindowInfo, apps: &[&str]) -> bool {
    names(window).any(|name| {
        let leaf = name.rsplit('.').next().unwrap_or(&name);
        apps.contains(&name.as_str()) || apps.contains(&leaf)
    })
}

/// Whether an app by this name keeps passwords.
pub(crate) fn is_password_app_name(name: &str) -> bool {
    let name = name.trim().to_ascii_lowercase();
    let leaf = name.rsplit('.').next().unwrap_or(&name);
    PASSWORD_APPS.contains(&name.as_str()) || PASSWORD_APPS.contains(&leaf)
}

/// The processes of the password managers that have a window. An app can
/// give the accessibility bus another name than its windows have.
pub(crate) async fn password_app_pids() -> Vec<u32> {
    // Unit tests must not depend on what the real desktop shows.
    if cfg!(test) {
        return Vec::new();
    }
    let windows = crate::windowing::list_windows().await.unwrap_or_default();
    windows
        .iter()
        .filter(|window| is_password_app(window))
        .filter_map(|window| window.pid)
        .collect()
}

pub(crate) fn is_password_app(window: &WindowInfo) -> bool {
    is_one_of(window, &PASSWORD_APPS)
}

/// Why no input may be sent now: a window is open that only the user answers.
pub(crate) async fn prompt_refusal() -> Option<String> {
    // Unit tests must not depend on what the real desktop shows.
    if cfg!(test) {
        return None;
    }
    if crate::indicator::is_gnome_session() && shell_prompt().await.unwrap_or(false) {
        return Some(refusal("a dialog of the desktop"));
    }
    let windows = crate::windowing::list_windows().await.ok()?;
    for window in windows.iter().filter(|window| !window.hidden) {
        let portal = is_one_of(window, &PORTAL_APPS);
        if !portal && !is_one_of(window, &PROMPT_APPS) {
            continue;
        }
        if portal && is_file_dialog(window).await {
            continue;
        }
        return Some(refusal(&match window.title.as_deref() {
            Some(title) if !title.is_empty() => format!("the window \"{title}\""),
            _ => "a window without a title".to_string(),
        }));
    }
    None
}

fn refusal(place: &str) -> String {
    format!("Not sent: the system is asking the user for permission in {place}. Only the user may answer it. Tell them it is waiting, and go on after they have answered.")
}

/// Whether GNOME Shell shows a dialog of its own, such as the one that asks
/// for the password. Those are not in the window list.
async fn shell_prompt() -> Result<bool> {
    Ok(shell_state("prompt").await?.is_string())
}

async fn shell_state(key: &str) -> Result<serde_json::Value> {
    let connection = zbus::Connection::session().await?;
    let state = crate::indicator::gnome_indicator_state(&connection).await?;
    let mut state: serde_json::Value = serde_json::from_str(&state)?;
    Ok(state[key].take())
}

/// A permission window has buttons and switches. A file dialog also has a
/// field to type in and a list of files.
async fn is_file_dialog(window: &WindowInfo) -> bool {
    let Some(pid) = window.pid else {
        return false;
    };
    let Ok(nodes) = crate::atspi_tree::snapshot_tree(None, Some(pid), 400, 24).await else {
        return false;
    };
    let role = |names: &[&str]| nodes.iter().any(|node| names.contains(&node.role.as_str()));
    role(&["file chooser"])
        || nodes.iter().any(|node| node.supports_editable_text)
            && role(&["table", "tree", "tree table", "list", "list box", "icon"])
}

type Rect = (i64, i64, i64, i64);

/// `rect` without the part that `cover` hides, as up to four rectangles given
/// by their left, top, right and bottom edges.
fn without(rect: Rect, cover: Rect) -> Vec<Rect> {
    let (left, top, right, bottom) = rect;
    let (cl, ct, cr, cb) = (
        cover.0.max(left),
        cover.1.max(top),
        cover.2.min(right),
        cover.3.min(bottom),
    );
    if cl >= cr || ct >= cb {
        return vec![rect];
    }
    [
        (left, top, right, ct),
        (left, cb, right, bottom),
        (left, ct, cl, cb),
        (cr, ct, right, cb),
    ]
    .into_iter()
    .filter(|(l, t, r, b)| l < r && t < b)
    .collect()
}

/// Whether the window can be on the screen at all.
fn may_show(window: &WindowInfo, focused: Option<&WindowInfo>) -> bool {
    if window.hidden {
        return false;
    }
    // GNOME shows one workspace on every monitor. Elsewhere each monitor can
    // show another one, so the workspace says nothing.
    let one_workspace = window.backend == crate::windowing::GNOME_SHELL_EXTENSION_BACKEND;
    match (one_workspace, window.workspace, focused) {
        (true, Some(own), Some(focused)) => focused.workspace.is_none_or(|now| now == own),
        _ => true,
    }
}

/// Paints password managers black. The focused window is on top, so what it
/// covers stays as it is.
pub(crate) async fn cover_password_apps(
    capture: RawScreenshotCapture,
) -> Result<RawScreenshotCapture> {
    let Ok(windows) = crate::windowing::list_windows().await else {
        return Ok(capture);
    };
    if !windows
        .iter()
        .any(|window| is_password_app(window) && !window.hidden)
    {
        return Ok(capture);
    }
    if crate::indicator::is_gnome_session() && shell_state("overview").await? == true {
        bail!("the overview shows a small picture of an open password manager, so no picture was taken; leave the overview with Escape first");
    }
    let focused = windows.iter().find(|window| window.focused);
    let secret: Vec<_> = windows
        .iter()
        .filter(|window| is_password_app(window) && may_show(window, focused))
        .collect();
    const UNKNOWN: &str = "a password manager is open and its place on the screen is not known, so no picture was taken; ask the user to close or minimise it";
    let size = (capture.width, capture.height);
    let cover = match focused.filter(|window| !is_password_app(window)) {
        Some(window) if has_place(window) => {
            Some(crate::server::window_rect_in_capture(window, size).await?)
        }
        _ => None,
    };
    if secret.is_empty() {
        return Ok(capture);
    }
    let mut areas = Vec::new();
    for window in secret {
        if !has_place(window) {
            bail!(UNKNOWN);
        }
        let rect = crate::server::window_rect_in_capture(window, size)
            .await
            .context(UNKNOWN)?;
        areas.extend(match cover {
            Some(cover) => without(edges(rect), edges(cover)),
            None => vec![edges(rect)],
        });
    }
    crate::screenshot_impl::run_image_task(move || paint(capture, &areas)).await
}

fn has_place(window: &WindowInfo) -> bool {
    matches!(
        window.bounds,
        Some(WindowBounds {
            x: Some(_),
            y: Some(_),
            ..
        })
    )
}

fn edges((x, y, width, height): (i32, i32, u32, u32)) -> Rect {
    let (x, y) = (i64::from(x), i64::from(y));
    (x, y, x + i64::from(width), y + i64::from(height))
}

fn paint(mut capture: RawScreenshotCapture, areas: &[Rect]) -> Result<RawScreenshotCapture> {
    let mut picture = image::load_from_memory(&capture.bytes)
        .context("could not read the picture to cover a password manager")?
        .to_rgba8();
    let (width, height) = (i64::from(picture.width()), i64::from(picture.height()));
    for &(left, top, right, bottom) in areas {
        for y in top.clamp(0, height)..bottom.clamp(0, height) {
            for x in left.clamp(0, width)..right.clamp(0, width) {
                picture.put_pixel(x as u32, y as u32, image::Rgba([0, 0, 0, 255]));
            }
        }
    }
    let mut bytes = Vec::new();
    picture.write_to(&mut Cursor::new(&mut bytes), image::ImageFormat::Png)?;
    capture.bytes = bytes;
    capture.mime_type = "image/png".to_string();
    Ok(capture)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn window(app_id: &str) -> WindowInfo {
        WindowInfo {
            window_id: 1,
            title: None,
            app_id: Some(app_id.to_string()),
            wm_class: None,
            pid: None,
            bounds: None,
            workspace: None,
            focused: false,
            hidden: false,
            client_type: None,
            backend: String::new(),
            terminal: None,
        }
    }

    #[test]
    fn apps_are_known_by_their_whole_name() {
        for id in [
            "org.keepassxc.KeePassXC.desktop",
            "Bitwarden",
            "org.gnome.World.Secrets",
        ] {
            assert!(is_password_app(&window(id)), "{id}");
        }
        for id in ["org.gnome.TextEditor", "secrets-of-chess", "firefox"] {
            assert!(!is_password_app(&window(id)), "{id}");
        }
        assert!(is_one_of(
            &window("org.freedesktop.impl.portal.desktop.kde"),
            &PORTAL_APPS
        ));
        assert!(!is_one_of(&window("org.kde.dolphin"), &PORTAL_APPS));
    }

    #[test]
    fn the_covered_part_is_left_out() {
        let area = |rects: &[Rect]| {
            rects
                .iter()
                .map(|(l, t, r, b)| (r - l) * (b - t))
                .sum::<i64>()
        };
        let rect = (0, 0, 100, 100);
        assert_eq!(without(rect, (200, 0, 300, 100)), [rect]);
        assert!(without(rect, (-5, -5, 105, 105)).is_empty());
        assert_eq!(area(&without(rect, (25, 25, 75, 75))), 7500);
        assert_eq!(area(&without(rect, (50, -10, 200, 50))), 7500);
    }

    #[test]
    fn a_window_on_another_gnome_workspace_does_not_show() {
        let mut secret = window("Bitwarden");
        secret.backend = crate::windowing::GNOME_SHELL_EXTENSION_BACKEND.to_string();
        secret.workspace = Some(1);
        let mut focused = window("firefox");
        focused.workspace = Some(0);
        assert!(!may_show(&secret, Some(&focused)));
        focused.workspace = Some(1);
        assert!(may_show(&secret, Some(&focused)));
        secret.hidden = true;
        assert!(!may_show(&secret, Some(&focused)));
    }

    #[test]
    fn painting_blackens_only_the_area() {
        let mut bytes = Vec::new();
        image::RgbaImage::from_pixel(10, 10, image::Rgba([200, 10, 10, 255]))
            .write_to(&mut Cursor::new(&mut bytes), image::ImageFormat::Png)
            .unwrap();
        let capture = RawScreenshotCapture {
            mime_type: "image/png".to_string(),
            bytes,
            source: "test".to_string(),
            width: 10,
            height: 10,
        };
        let painted = paint(capture, &[(-3, 2, 5, 40)]).unwrap();
        let picture = image::load_from_memory(&painted.bytes).unwrap().to_rgba8();
        assert_eq!(picture.get_pixel(0, 2).0, [0, 0, 0, 255]);
        assert_eq!(picture.get_pixel(4, 9).0, [0, 0, 0, 255]);
        assert_eq!(picture.get_pixel(5, 5).0, [200, 10, 10, 255]);
        assert_eq!(picture.get_pixel(0, 1).0, [200, 10, 10, 255]);
    }
}
