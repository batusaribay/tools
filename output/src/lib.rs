//! Output modes for rendered text.
//!
//! Paged output is the default when stdout is a terminal: the text goes through
//! `$PAGER`, or less when it is unset. Piped output stays plain, `NO_PAGER`
//! turns paging off, and `--slow` prints at 1200 chars/min instead.

use std::env;
use std::ffi::OsStr;
use std::io::{self, IsTerminal, Write};
use std::path::Path;
use std::process::{Command, Stdio};
use std::thread;
use std::time::Duration;

const SLOW_CPM: u64 = 1200;
const SLOW_DELAY: Duration = Duration::from_micros(60_000_000 / SLOW_CPM);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode {
    Stdout,
    Pager,
    Slow,
}

impl Mode {
    /// Paging is implicit on a terminal with a usable pager. `--slow` wins
    /// because it writes the text itself, and `--no-pager` keeps stdout plain.
    pub fn resolve(no_pager: bool, slow: bool) -> Self {
        Self::decide(slow, !no_pager && paging_allowed())
    }

    fn decide(slow: bool, page: bool) -> Self {
        match (slow, page) {
            (true, _) => Self::Slow,
            (_, true) => Self::Pager,
            _ => Self::Stdout,
        }
    }

    /// Colors are lost when text is slowed character by character.
    pub fn decorated(self) -> bool {
        !matches!(self, Self::Slow)
    }
}

/// Only an interactive terminal can scroll, and a caller that pipes the output
/// wants bytes rather than a full-screen program.
fn paging_allowed() -> bool {
    allowed(io::stdout().is_terminal(), pager_disabled())
}

fn allowed(is_terminal: bool, disabled: bool) -> bool {
    is_terminal && !disabled
}

fn pager_disabled() -> bool {
    disabled_from(
        env::var_os("NO_PAGER").as_deref(),
        env::var_os("TERM").as_deref(),
    )
}

fn disabled_from(no_pager: Option<&OsStr>, term: Option<&OsStr>) -> bool {
    let no_pager = no_pager.is_some_and(|value| !value.is_empty() && value != "0");
    let dumb = term.is_some_and(|term| term == "dumb");
    no_pager || dumb
}

pub fn write(text: &str, mode: Mode) -> io::Result<()> {
    match mode {
        Mode::Stdout => write_stdout(text),
        Mode::Pager => write_pager(text),
        Mode::Slow => write_slow(text),
    }
}

fn write_stdout(text: &str) -> io::Result<()> {
    let mut stdout = io::stdout().lock();
    stdout.write_all(text.as_bytes())?;
    stdout.flush()
}

fn write_pager(text: &str) -> io::Result<()> {
    let (program, arguments) = pager_command();
    let mut command = Command::new(&program);
    command.args(&arguments);
    // `-R` keeps colors and `-F` skips the pager when the text fits one screen,
    // so short output does not flash a full-screen program. Both are less
    // options; `$LESS` still applies and the user's own flags win.
    if is_less(&program) {
        command.args(less_flags(&arguments));
    }

    let mut child = match command.stdin(Stdio::piped()).spawn() {
        Ok(child) => child,
        // Paging is the default, so a missing pager must not break the command.
        Err(_) => return write_stdout(text),
    };

    if let Some(mut stdin) = child.stdin.take() {
        match stdin.write_all(text.as_bytes()) {
            Ok(()) => {}
            Err(error) if error.kind() == io::ErrorKind::BrokenPipe => {}
            Err(error) => return Err(error),
        }
    }

    let status = child.wait()?;
    if status.success() {
        Ok(())
    } else {
        Err(io::Error::other(format!("{program} exited with an error")))
    }
}

fn pager_command() -> (String, Vec<String>) {
    let value = env::var("PAGER")
        .ok()
        .map(|value| value.trim().to_string())
        .filter(|value| !value.is_empty())
        .unwrap_or_else(|| "less".to_string());

    let mut parts = split_command(&value);
    if parts.is_empty() {
        return ("less".to_string(), Vec::new());
    }
    let program = parts.remove(0);
    (program, parts)
}

fn split_command(text: &str) -> Vec<String> {
    let mut parts = Vec::new();
    let mut current = String::new();
    let mut quote = None;
    let mut started = false;

    for character in text.chars() {
        match quote {
            Some(open) if character == open => quote = None,
            Some(_) => current.push(character),
            None if character == '"' || character == '\'' => {
                quote = Some(character);
                started = true;
            }
            None if character.is_whitespace() => {
                if started {
                    parts.push(std::mem::take(&mut current));
                    started = false;
                }
            }
            None => {
                current.push(character);
                started = true;
            }
        }
    }

    if started {
        parts.push(current);
    }
    parts
}

fn is_less(program: &str) -> bool {
    let Some(name) = Path::new(program)
        .file_name()
        .and_then(|name| name.to_str())
    else {
        return false;
    };
    let name = name.strip_suffix(".exe").unwrap_or(name);
    name.eq_ignore_ascii_case("less")
}

fn less_flags(arguments: &[String]) -> Vec<&'static str> {
    ["-F", "-R"]
        .into_iter()
        .filter(|flag| !has_flag(arguments, flag))
        .collect()
}

fn has_flag(arguments: &[String], flag: &str) -> bool {
    let short = flag.as_bytes()[1] as char;
    let long = match short {
        'F' => "--quit-if-one-screen",
        'R' => "--RAW-CONTROL-CHARS",
        _ => "",
    };
    arguments.iter().any(|argument| {
        argument == flag || argument == long || short_flags(argument).contains(short)
    })
}

/// The leading cluster of boolean short options, stopping at the first option
/// that takes a value, so `-pERROR` is a search pattern and not a bundle of F
/// and R. A leading `+` turns an option off but still counts as the user's
/// choice, so `-+F` is not overwritten with `-F`.
fn short_flags(argument: &str) -> &str {
    const VALUE_OPTIONS: &str = "bhjkoOpPtTxyz#";
    let Some(rest) = argument.strip_prefix('-') else {
        return "";
    };
    if rest.starts_with('-') {
        return "";
    }
    let rest = rest.strip_prefix('+').unwrap_or(rest);
    let end = rest
        .find(|character| VALUE_OPTIONS.contains(character))
        .unwrap_or(rest.len());
    &rest[..end]
}

fn write_slow(text: &str) -> io::Result<()> {
    let mut stdout = io::stdout().lock();
    for character in text.chars() {
        let mut buffer = [0; 4];
        if let Err(error) = stdout.write_all(character.encode_utf8(&mut buffer).as_bytes()) {
            if error.kind() == io::ErrorKind::BrokenPipe {
                return Ok(());
            }
            return Err(error);
        }
        stdout.flush()?;
        thread::sleep(SLOW_DELAY);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pages_a_terminal_unless_disabled() {
        assert_eq!(Mode::decide(false, true), Mode::Pager);
        assert_eq!(Mode::decide(false, false), Mode::Stdout);
    }

    #[test]
    fn slow_wins_over_paging() {
        assert_eq!(Mode::decide(true, true), Mode::Slow);
        assert_eq!(Mode::decide(true, false), Mode::Slow);
    }

    #[test]
    fn no_pager_keeps_stdout_plain() {
        assert_eq!(Mode::resolve(true, false), Mode::Stdout);
    }

    #[test]
    fn slow_drops_color() {
        assert!(!Mode::Slow.decorated());
        assert!(Mode::Stdout.decorated());
        assert!(Mode::Pager.decorated());
    }

    #[test]
    fn splits_pager_commands() {
        assert_eq!(split_command("less"), vec!["less"]);
        assert_eq!(split_command("less -X -R"), vec!["less", "-X", "-R"]);
        assert_eq!(
            split_command("  bat   --paging=always "),
            vec!["bat", "--paging=always"]
        );
        assert_eq!(
            split_command("\"/opt/my pager/pager\" --wait"),
            vec!["/opt/my pager/pager", "--wait"]
        );
        assert_eq!(split_command("''"), vec![""]);
        assert!(split_command("   ").is_empty());
    }

    #[test]
    fn recognises_less_by_basename() {
        assert!(is_less("less"));
        assert!(is_less("/usr/bin/less"));
        assert!(is_less("/usr/bin/LESS"));
        assert!(is_less("less.exe"));
        assert!(!is_less("bat"));
        assert!(!is_less("/usr/bin/more"));
    }

    #[test]
    fn adds_the_less_flags_without_duplicating_them() {
        assert_eq!(less_flags(&[]), vec!["-F", "-R"]);
        assert_eq!(less_flags(&["-X".to_string()]), vec!["-F", "-R"]);
        assert_eq!(less_flags(&["-R".to_string()]), vec!["-F"]);
        assert_eq!(less_flags(&["-F".to_string()]), vec!["-R"]);
        assert!(less_flags(&["-FR".to_string()]).is_empty());
        assert!(less_flags(&["-RFX".to_string()]).is_empty());
    }

    #[test]
    fn spots_short_and_long_less_flags() {
        let arguments =
            |list: &[&str]| list.iter().map(|item| item.to_string()).collect::<Vec<_>>();
        assert!(has_flag(&arguments(&["-R"]), "-R"));
        assert!(has_flag(&arguments(&["-FR"]), "-F"));
        assert!(has_flag(&arguments(&["--quit-if-one-screen"]), "-F"));
        assert!(has_flag(&arguments(&["--RAW-CONTROL-CHARS"]), "-R"));
        assert!(!has_flag(&arguments(&["-X"]), "-R"));
        assert!(!has_flag(&arguments(&["--paging=always"]), "-F"));
        assert!(!has_flag(&arguments(&["-"]), "-F"));
    }

    #[test]
    fn ignores_option_values_when_bundling_flags() {
        let arguments =
            |list: &[&str]| list.iter().map(|item| item.to_string()).collect::<Vec<_>>();
        // -p takes a value, so ERROR is a pattern rather than F and R flags.
        assert!(!has_flag(&arguments(&["-pERROR"]), "-R"));
        assert!(!has_flag(&arguments(&["-Pfoo"]), "-F"));
        assert!(!has_flag(&arguments(&["-x4"]), "-R"));
        // A leading + disables an option, which must not be overwritten.
        assert!(has_flag(&arguments(&["-+F"]), "-F"));
        assert!(has_flag(&arguments(&["-+R"]), "-R"));
    }

    #[test]
    fn pages_only_a_terminal_without_an_opt_out() {
        assert!(allowed(true, false));
        assert!(!allowed(false, false));
        assert!(!allowed(true, true));
    }

    #[test]
    fn reads_the_opt_out_environment() {
        let none: Option<&OsStr> = None;
        assert!(!disabled_from(none, none));
        assert!(!disabled_from(Some(OsStr::new("")), none));
        assert!(!disabled_from(Some(OsStr::new("0")), none));
        assert!(disabled_from(Some(OsStr::new("1")), none));
        assert!(!disabled_from(none, Some(OsStr::new("xterm-256color"))));
        assert!(disabled_from(none, Some(OsStr::new("dumb"))));
    }
}
