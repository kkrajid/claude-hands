# Contributing

Bug reports and changes are welcome, in Malayalam or English.

- **A problem:** open an [issue](https://github.com/kkrajid/claude-hands/issues) with your Linux, your desktop, what you asked and what happened. Leave private things out of screenshots.
- **A security problem:** see [SECURITY.md](SECURITY.md).
- **A change:** open a pull request that does one thing, and say how you tested it.

Before you open a pull request:

```bash
cargo fmt --all -- --check
cargo clippy --locked --all-targets
cargo test --locked
claude plugin validate .
```

`scripts/any_desktop_test.py` tests a desktop inside a container, and `scripts/headless_visual_test.py` and `scripts/headless_features_test.py` test GNOME in a hidden session. Say which ones you ran.

A problem that also happens with the original [computer-use-linux](https://github.com/agent-sh/computer-use-linux) is best fixed there.
