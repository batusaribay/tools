//! Semantic ANSI styles for terminal readers.
//!
//! A theme only decides whether stdout is a terminal. It never reads the
//! environment: the terminal palette owns the actual colors, and a piped run
//! is plain by construction.

use std::io::IsTerminal;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Role {
    Normal,
    Heading,
    Accent,
    Bold,
    Muted,
    Italic,
    Code,
    Success,
    Error,
}

#[derive(Clone, Copy, Debug)]
pub struct Theme {
    enabled: bool,
}

impl Theme {
    pub const PLAIN: Self = Self { enabled: false };

    /// Colors only when stdout is a terminal, so a pipe always gets plain text.
    pub fn auto() -> Self {
        Self {
            enabled: std::io::stdout().is_terminal(),
        }
    }

    pub const fn new(enabled: bool) -> Self {
        Self { enabled }
    }

    pub const fn plain() -> Self {
        Self::PLAIN
    }

    pub const fn enabled(self) -> bool {
        self.enabled
    }

    pub fn paint(self, role: Role, text: &str) -> String {
        let code = match role {
            Role::Normal => return text.to_string(),
            Role::Heading => "1;36",
            Role::Accent => "36",
            Role::Bold => "1",
            Role::Muted => "2",
            Role::Italic => "3",
            Role::Code => "4",
            Role::Success => "32",
            Role::Error => "31",
        };
        if !self.enabled {
            return text.to_string();
        }
        format!("\x1b[{code}m{text}\x1b[0m")
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn paints_with_the_palette() {
        let theme = Theme::new(true);
        assert_eq!(
            theme.paint(Role::Heading, "title"),
            "\x1b[1;36mtitle\x1b[0m"
        );
        assert_eq!(theme.paint(Role::Accent, "accent"), "\x1b[36maccent\x1b[0m");
        assert_eq!(theme.paint(Role::Success, "ok"), "\x1b[32mok\x1b[0m");
        assert_eq!(theme.paint(Role::Error, "bad"), "\x1b[31mbad\x1b[0m");
    }

    #[test]
    fn plain_and_normal_stay_text() {
        assert_eq!(Theme::plain().paint(Role::Heading, "title"), "title");
        assert_eq!(Theme::PLAIN.paint(Role::Bold, "bold"), "bold");
        assert_eq!(Theme::new(true).paint(Role::Normal, "body"), "body");
    }
}
