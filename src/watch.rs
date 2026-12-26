//! Watches the screen for a while: captures it over and over, notes what
//! changed when, and keeps a few pictures of the moments that matter.

use crate::screenshot::RawScreenshotCapture;
use anyhow::{Context, Result};
use serde::Serialize;
use std::time::{Duration, Instant};

/// Luma steps a pixel must differ by, above compression and dithering noise.
const PIXEL_STEP: u8 = 18;
/// Share of the watched pixels that make a change; a blinking caret is less.
const CHANGED_SHARE: f64 = 0.0015;
/// Every n-th pixel in both directions is compared.
const SAMPLE: u32 = 4;
/// How long an unchanged screen is watched before giving up on a change.
const START_QUIET: Duration = Duration::from_millis(1200);
const MAX_KEPT: usize = 24;
const MAX_CHANGES: usize = 12;

/// A rectangle in capture pixels.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
pub(crate) struct Area {
    pub(crate) x: i32,
    pub(crate) y: i32,
    pub(crate) width: i32,
    pub(crate) height: i32,
}

impl Area {
    fn contains(&self, x: i32, y: i32) -> bool {
        x >= self.x && y >= self.y && x < self.x + self.width && y < self.y + self.height
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum Until {
    /// Something changed and the screen has been still since.
    Settled,
    /// The first change.
    Change,
    /// The whole time.
    Duration,
}

/// A sparse luma copy of one capture.
struct Sample {
    width: u32,
    height: u32,
    luma: Vec<u8>,
}

impl Sample {
    fn decode(png: &[u8]) -> Result<Self> {
        let image = image::load_from_memory(png)
            .context("failed to decode a watched frame")?
            .into_rgb8();
        let (width, height) = (
            image.width().div_ceil(SAMPLE),
            image.height().div_ceil(SAMPLE),
        );
        let mut luma = Vec::with_capacity((width * height) as usize);
        for y in 0..height {
            for x in 0..width {
                let [r, g, b] = image.get_pixel(x * SAMPLE, y * SAMPLE).0;
                luma.push(
                    ((u32::from(r) * 77 + u32::from(g) * 150 + u32::from(b) * 29) >> 8) as u8,
                );
            }
        }
        Ok(Self {
            width,
            height,
            luma,
        })
    }

    /// The share of watched pixels that differ, and the area around them.
    fn difference(&self, other: &Self, ignore: &[Area]) -> (f64, Option<Area>) {
        if (self.width, self.height) != (other.width, other.height) {
            let whole = Area {
                x: 0,
                y: 0,
                width: (self.width * SAMPLE) as i32,
                height: (self.height * SAMPLE) as i32,
            };
            return (1.0, Some(whole));
        }
        let (mut left, mut top, mut right, mut bottom) = (i32::MAX, i32::MAX, -1, -1);
        let mut changed = 0_u32;
        for (index, (a, b)) in self.luma.iter().zip(&other.luma).enumerate() {
            if a.abs_diff(*b) < PIXEL_STEP {
                continue;
            }
            let x = (index as u32 % self.width * SAMPLE) as i32;
            let y = (index as u32 / self.width * SAMPLE) as i32;
            if ignore.iter().any(|area| area.contains(x, y)) {
                continue;
            }
            changed += 1;
            left = left.min(x);
            top = top.min(y);
            right = right.max(x);
            bottom = bottom.max(y);
        }
        let share = f64::from(changed) / self.luma.len().max(1) as f64;
        let area = (changed > 0).then_some(Area {
            x: left,
            y: top,
            width: right - left + SAMPLE as i32,
            height: bottom - top + SAMPLE as i32,
        });
        (share, area)
    }
}

#[derive(Debug, Clone, Serialize)]
pub(crate) struct Change {
    pub(crate) at_ms: u64,
    pub(crate) changed_percent: f64,
    pub(crate) area: Area,
}

pub(crate) struct Frame {
    pub(crate) at_ms: u64,
    pub(crate) capture: RawScreenshotCapture,
}

pub(crate) struct Watched {
    pub(crate) frames_seen: usize,
    pub(crate) elapsed_ms: u64,
    pub(crate) stopped_because: &'static str,
    pub(crate) change_count: usize,
    pub(crate) changes: Vec<Change>,
    pub(crate) frames: Vec<Frame>,
}

/// Up to `count` indexes out of `len`, evenly spread, always with the last.
fn spread(len: usize, count: usize) -> Vec<usize> {
    let count = count.clamp(1, len.max(1)).min(len);
    match count {
        0 => Vec::new(),
        1 => vec![len - 1],
        _ => (0..count)
            .map(|step| step * (len - 1) / (count - 1))
            .collect(),
    }
}

/// Why watching ends now, if it does.
fn end_reason(
    until: Until,
    since_start: Duration,
    last_change: Option<Duration>,
    settle: Duration,
    limit: Duration,
) -> Option<&'static str> {
    let still = since_start.saturating_sub(last_change.unwrap_or_default());
    match (until, last_change) {
        (Until::Change, Some(_)) => return Some("changed"),
        (Until::Settled, Some(_)) if still >= settle => return Some("settled"),
        (Until::Settled, None) if still >= settle.max(START_QUIET) => {
            return Some("nothing_changed")
        }
        _ => {}
    }
    (since_start >= limit).then_some("time_up")
}

pub(crate) async fn watch(
    until: Until,
    limit: Duration,
    settle: Duration,
    max_images: usize,
    ignore: &[Area],
) -> Result<Watched> {
    let started = Instant::now();
    let mut frames: Vec<Frame> = Vec::new();
    let mut changes: Vec<Change> = Vec::new();
    let mut previous: Option<Sample> = None;
    let mut last_change = None;
    let mut frames_seen = 0;
    let mut change_count = 0;
    let stopped_because = loop {
        let at = started.elapsed();
        let capture = crate::screenshot_impl::capture_screenshot_raw().await?;
        let (capture, sample) = crate::screenshot_impl::run_image_task(move || {
            let sample = Sample::decode(&capture.bytes)?;
            Ok((capture, sample))
        })
        .await?;
        frames_seen += 1;
        let at_ms = at.as_millis() as u64;
        let (share, area) = previous
            .as_ref()
            .map_or((0.0, None), |old| old.difference(&sample, ignore));
        if let (true, Some(area)) = (share >= CHANGED_SHARE, area) {
            last_change = Some(at);
            change_count += 1;
            if changes.len() < MAX_CHANGES {
                changes.push(Change {
                    at_ms,
                    changed_percent: (share * 1000.0).round() / 10.0,
                    area,
                });
            }
        }
        let is_new = frames.is_empty() || last_change == Some(at);
        if !is_new && frames.len() > 1 {
            // The same picture again, perhaps with a small late difference.
            frames.pop();
        }
        frames.push(Frame { at_ms, capture });
        if frames.len() > MAX_KEPT {
            // Every other one goes; the first and the newest stay.
            let newest = frames.len() - 1;
            let mut index = 0;
            frames.retain(|_| {
                index += 1;
                (index - 1) % 2 == 0 || index - 1 == newest
            });
        }
        previous = Some(sample);
        if crate::takeover::check().is_err() {
            break "user_moved_mouse";
        }
        if let Some(reason) = end_reason(until, started.elapsed(), last_change, settle, limit) {
            break reason;
        }
    };
    let keep = spread(frames.len(), if change_count == 0 { 1 } else { max_images });
    let mut index = 0;
    frames.retain(|_| {
        index += 1;
        keep.contains(&(index - 1))
    });
    Ok(Watched {
        frames_seen,
        elapsed_ms: started.elapsed().as_millis() as u64,
        stopped_because,
        change_count,
        changes,
        frames,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample(paint: impl Fn(u32, u32) -> u8) -> Sample {
        let (width, height) = (100, 50);
        let luma = (0..width * height)
            .map(|index| paint(index % width, index / width))
            .collect();
        Sample {
            width,
            height,
            luma,
        }
    }

    #[test]
    fn a_change_is_measured_and_located() {
        let before = sample(|_, _| 40);
        let after = sample(|x, y| {
            if (10..20).contains(&x) && (5..10).contains(&y) {
                200
            } else {
                45
            }
        });
        let (share, area) = before.difference(&after, &[]);
        assert!((share - 0.01).abs() < 1e-9);
        let area = area.unwrap();
        assert_eq!((area.x, area.y, area.width, area.height), (40, 20, 40, 20));
        assert_eq!(before.difference(&after, &[area]), (0.0, None));
    }

    #[test]
    fn watching_ends_when_the_screen_is_still_after_a_change() {
        let ms = Duration::from_millis;
        let end = |until, now, change| end_reason(until, ms(now), change, ms(500), ms(5000));
        assert_eq!(end(Until::Settled, 800, None), None);
        assert_eq!(end(Until::Settled, 1200, None), Some("nothing_changed"));
        assert_eq!(end(Until::Settled, 1400, Some(ms(1000))), None);
        assert_eq!(end(Until::Settled, 1500, Some(ms(1000))), Some("settled"));
        assert_eq!(end(Until::Change, 1000, Some(ms(1000))), Some("changed"));
        assert_eq!(end(Until::Duration, 4000, Some(ms(1000))), None);
        assert_eq!(end(Until::Settled, 5000, Some(ms(4900))), Some("time_up"));
    }

    #[test]
    fn kept_pictures_are_spread_and_end_with_the_last() {
        assert_eq!(spread(9, 3), [0, 4, 8]);
        assert_eq!(spread(2, 3), [0, 1]);
        assert_eq!(spread(5, 1), [4]);
        assert!(spread(0, 3).is_empty());
    }
}
