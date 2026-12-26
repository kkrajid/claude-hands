//! What the user asked to keep: notes for single apps and named tasks. Both
//! are small private JSON files in `~/.config/claude-hands`.

use anyhow::{bail, Context, Result};
use serde::{de::DeserializeOwned, Serialize};
use std::collections::BTreeMap;
use std::io::Write;
use std::os::unix::fs::{DirBuilderExt, OpenOptionsExt};
use std::path::PathBuf;

const NOTES: &str = "notes.json";
const ROUTINES: &str = "routines.json";
const MAX_ROUTINES: usize = 100;

fn folder() -> Result<PathBuf> {
    let config = std::env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .or_else(|| std::env::var_os("HOME").map(|home| PathBuf::from(home).join(".config")))
        .context("HOME is not set")?;
    Ok(config.join("claude-hands"))
}

fn read<T: DeserializeOwned + Default>(name: &str) -> Result<T> {
    let path = folder()?.join(name);
    match std::fs::read(&path) {
        Ok(bytes) => serde_json::from_slice(&bytes)
            .with_context(|| format!("{} is not readable", path.display())),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(T::default()),
        Err(error) => Err(error).with_context(|| format!("could not read {}", path.display())),
    }
}

fn write<T: Serialize>(name: &str, value: &T) -> Result<()> {
    let folder = folder()?;
    std::fs::DirBuilder::new()
        .recursive(true)
        .mode(0o700)
        .create(&folder)?;
    let fresh = folder.join(format!(".{name}.{}", std::process::id()));
    let _ = std::fs::remove_file(&fresh);
    let mut file = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&fresh)?;
    file.write_all(&serde_json::to_vec_pretty(value)?)?;
    std::fs::rename(&fresh, folder.join(name))?;
    Ok(())
}

/// Lower case, with anything but letters and digits as one space.
fn plain(name: &str) -> String {
    name.to_lowercase()
        .split(|c: char| !c.is_alphanumeric() && !unicode_mark(c))
        .filter(|word| !word.is_empty())
        .collect::<Vec<_>>()
        .join(" ")
}

/// Vowel signs and joiners of Indic scripts are not letters to Rust.
fn unicode_mark(c: char) -> bool {
    matches!(c, '\u{0900}'..='\u{0DFF}' | '\u{200C}' | '\u{200D}')
}

/// The user's notes for an app known by any of these names.
pub(crate) fn notes_for<'a>(names: impl IntoIterator<Item = &'a str>) -> Vec<String> {
    read::<BTreeMap<String, Vec<String>>>(NOTES)
        .map(|notes| pick_notes(&notes, names))
        .unwrap_or_default()
}

fn pick_notes<'a>(
    notes: &BTreeMap<String, Vec<String>>,
    names: impl IntoIterator<Item = &'a str>,
) -> Vec<String> {
    let names: Vec<_> = names
        .into_iter()
        .map(|name| format!(" {} ", plain(name)))
        .collect();
    notes
        .iter()
        .filter(|(app, _)| {
            let app = plain(app);
            !app.is_empty() && names.iter().any(|name| name.contains(&format!(" {app} ")))
        })
        .flat_map(|(_, lines)| lines.iter().cloned())
        .collect()
}

pub(crate) type Routines = BTreeMap<String, serde_json::Value>;

pub(crate) fn routines() -> Result<Routines> {
    read(ROUTINES)
}

pub(crate) fn routine(name: &str) -> Result<serde_json::Value> {
    let all = routines()?;
    match all.get(&plain(name)) {
        Some(steps) => Ok(steps.clone()),
        None => bail!(
            "no saved task is called \"{name}\"; saved: {}",
            all.keys().cloned().collect::<Vec<_>>().join(", ")
        ),
    }
}

pub(crate) fn save_routine(name: &str, steps: serde_json::Value) -> Result<String> {
    let name = plain(name);
    if name.is_empty() || name.chars().count() > 80 {
        bail!("a saved task needs a name of 1 to 80 letters");
    }
    let mut all = routines()?;
    if all.len() >= MAX_ROUTINES && !all.contains_key(&name) {
        bail!("{MAX_ROUTINES} tasks are saved already; delete one first");
    }
    all.insert(name.clone(), steps);
    write(ROUTINES, &all)?;
    Ok(name)
}

pub(crate) fn delete_routine(name: &str) -> Result<()> {
    let mut all = routines()?;
    if all.remove(&plain(name)).is_none() {
        bail!("no saved task is called \"{name}\"");
    }
    write(ROUTINES, &all)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn notes_go_with_their_app_only() {
        let notes = BTreeMap::from([
            ("Blender".to_string(), vec!["Use metres".to_string()]),
            ("chrome".to_string(), vec!["Private window".to_string()]),
        ]);
        assert_eq!(pick_notes(&notes, ["blender.desktop"]), ["Use metres"]);
        assert_eq!(pick_notes(&notes, ["google-chrome"]), ["Private window"]);
        assert!(pick_notes(&notes, ["chromedriver", "org.gnome.Nautilus"]).is_empty());
    }

    #[test]
    fn spoken_names_match_however_they_are_written() {
        assert_eq!(plain("  Morning-Mail! "), "morning mail");
        assert_eq!(plain("രാവിലത്തെ മെയിൽ"), "രാവിലത്തെ മെയിൽ");
    }
}
