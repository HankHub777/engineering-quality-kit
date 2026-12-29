# eqk-guard

An optional Claude Code hook. Before Claude runs tests or repository tools in a repository that **brings
its own tool executables**, it makes Claude Code ask you first. Everywhere else it says nothing.

It is **not a sandbox** and does not make an unknown repository safe. macOS and Linux only.

## Install

```bash
claude plugin marketplace add HankHub777/engineering-quality-kit
```

```bash
claude plugin install eqk-guard@engineering-quality-kit
```

Restart Claude Code afterwards. To switch it off, and on again:

```bash
claude plugin disable eqk-guard@engineering-quality-kit
```

```bash
claude plugin enable eqk-guard@engineering-quality-kit
```

It is separate from the `eqk` plugin (the skill), and neither needs the other.

## What you see

| Situation | What happens |
|---|---|
| The repository commits files under `.venv/bin`, `venv/bin` or `node_modules/.bin`, or has a "ruff" there that is only a script, and Claude is about to run pytest, npm test, mypy and the like | A question with the reason. No stops the command, Yes runs it. With `claude -p` nobody can answer, so the command is refused |
| The same kind of repository, and the guard cannot read the whole command (an apostrophe in a comment or a heredoc) but it mentions a checked tool | A question too, which can be unnecessary |
| Any other repository | Nothing |
| The guard fails on a command it should have checked | A message: "eqk-guard did not check this command: …". The command goes on under Claude Code's normal permissions |

## What it does not cover

- **A repository without such tools**, also when its `conftest.py` or its tests run harmful code.
- Install commands (`pip install -e .`, `npm install`), `make`, `pre-commit`, and running a script directly.
- Windows: there is no `/bin/sh`, so the hook cannot start. Do not install it there.
- A repository received with a prepared `.git` folder, which can hide the sign the guard looks for.
- Failures it cannot tell you about: when Claude Code cannot start the hook or stops it after 10 seconds, any
  message comes from Claude Code itself. When the guard cannot start Python, it recognizes commands by their
  name only, so `ruff` from an activated `.venv` gets no message, only a line in the log. The same goes for a
  command the guard cannot read: `ruff` from an activated `.venv` then gets no question.
- Linux is supported by design (POSIX sh, Python 3.9+), but the automated tests run on macOS only.

The [design notes and test results](https://github.com/HankHub777/engineering-quality-kit/blob/cf46aade3822db55cb13484b1ecc8a414c13fef5/docs/reviews/skill-evals/s6/guard/README.md) have the full scope.

## Is it asking too often?

The hook writes a line to a log in its data folder, on your machine only, for each repository in which it checks
a command, and for each failure: the repository path and the kind of command, never the command itself. From a clone of this repository:

```bash
python3 plugins/eqk-guard/usage.py --days 14
```

It counts the commands checked, the questions per repository and the failures. A question in a repository you
trust and work in is an unnecessary one. **Whether the guard should become the default is decided after two
weeks of ordinary use**: no questions in repositories without tools of their own, and few in your own.
