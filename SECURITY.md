# Security policy

The Hollow Shrine is a local game. It still writes saves, settings and logs to
the player's disk, accepts keyboard and controller input, and ships packaged
builds from this repository. Please report security problems privately.

## Supported versions

Security fixes go into the latest tagged `1.x` release and into `main`.
Versions before 1.0.0 were never published.

| Version | Supported |
| --- | --- |
| 1.0.x | Yes |
| `main` (unreleased) | Yes |
| < 1.0.0 | No |

A patched release is a patch version (`1.0.1`, …) following
[docs/release.md](docs/release.md).

## How to report a vulnerability

Do **not** open a public issue, discussion or pull request with exploit
details.

Use [GitHub's private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability).
That opens a draft
[security advisory](https://docs.github.com/en/code-security/security-advisories/working-with-repository-security-advisories/about-repository-security-advisories)
visible only to maintainers and you:

**[Report a vulnerability](https://github.com/NovrusShehaj/hollow-shrine/security/advisories/new)**

(Repository → **Security** → **Advisories** → **Report a vulnerability**.)

If that button is missing, private reporting has not been turned on yet. Open
a public issue with **no technical details** asking the maintainer to enable
**Private vulnerability reporting** under
Settings → Advanced Security, then submit the report through the advisory
form. Do not invent another contact channel.

Please include:

- The affected version (`hollow-shrine --version` or the title-screen version)
  and whether you ran a packaged build, the browser build, or from source
- OS and, if relevant, whether a controller was connected
- Steps to reproduce, or a proof of concept
- What an attacker could do (for example: write files outside the save
  directory, run code from a crafted save, or tamper with a release artifact)

Crash logs and saves may contain file paths with your user name. Edit those
out if you prefer; see [docs/support/crash-reports.md](docs/support/crash-reports.md).

## What to expect

This is a small, volunteer-maintained project. After a report:

1. We aim to **acknowledge** it within **7 days**.
2. We aim to say whether we accept it, and share a plan or status, within
   **30 days**.
3. We will coordinate a public advisory with you, usually after a patched
   release is tagged. Please do not disclose the issue publicly until then,
   or until we agree a date.

We may decline reports that are out of scope, already known, or that we
cannot reproduce. You will still hear back.

With your permission we will credit you in the advisory.

## Scope

**In scope**

- The game as shipped from this repository: source, packaged desktop builds
  and the optional browser build
- Handling of `save.json`, `settings.json`, logs and crash reports, including
  path handling and the `HOLLOW_SHRINE_DATA_DIR` override
- Keyboard and controller input that leads to unexpected file access or code
  execution without already controlling the player's machine
- The GitHub Actions release pipeline and the integrity of published release
  artifacts
- Vulnerabilities in dependencies **as they affect this game** (for example
  a pygame-ce bug that lets a crafted asset execute code when the game loads
  it)

**Out of scope**

- Gameplay bugs, crashes and save corruption **without** a security impact
  (use the
  [bug report](https://github.com/NovrusShehaj/hollow-shrine/issues/new/choose)
  template)
- Issues that require the attacker to already control the player's account
  or machine
- Local resource exhaustion (CPU, disk, memory) from running the game
- Findings from automated scanners with no demonstrated impact
- Vulnerabilities in Python, pygame-ce, SDL, PyInstaller, pygbag or other
  upstream projects that do not uniquely affect this game — report those
  upstream; mention them here only if a Hollow Shrine release is a practical
  attack path
- The itch.io storefront, GitHub itself, or other third-party services

## Safe harbor

We will not take legal action against good-faith research that follows this
policy: private reporting, no access to other people's machines or accounts,
and no public disclosure before we agree a date. Keep only what you need to
demonstrate the issue.
