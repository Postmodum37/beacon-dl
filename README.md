# Beacon DL

Download BeaconTV videos with all subtitle tracks. Outputs properly formatted files for media libraries.

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

## Installation

### Quick Run (No Install)

Run directly without installing using [uv](https://docs.astral.sh/uv/):

```bash
# From PyPI
uvx beacon-dl --help

# From GitHub (latest)
uvx --from git+https://github.com/Postmodum37/beacon-dl.git beacon-dl --help
```

### Permanent Install

```bash
# Install as a tool with uv
uv tool install beacon-dl

# Or with pip
pip install beacon-dl

# Or from GitHub
pip install git+https://github.com/Postmodum37/beacon-dl.git
```

### Development Install

```bash
git clone https://github.com/Postmodum37/beacon-dl.git
cd beacon-dl
uv pip install -e .
```

**Requirements:**
- Python 3.11+
- ffmpeg (`brew install ffmpeg` on macOS, `apt install ffmpeg` on Linux)
- Chromium browser (auto-installed on first run)

## Quick Start

```bash
# Download latest episode (requires auth)
beacon-dl --username user@example.com --password yourpassword

# Or with uvx
uvx beacon-dl -u user@example.com -p yourpassword

# Download specific episode
beacon-dl https://beacon.tv/content/c4-e007-episode-title -u user@example.com -p pass
```

## Commands

| Command | Description |
|---------|-------------|
| `beacon-dl [URL]` | Download latest episode or specific URL |
| `beacon-dl list-series` | Show all available series |
| `beacon-dl list-episodes <series>` | List episodes in a series |
| `beacon-dl search <query>` | Search episodes by title or description |
| `beacon-dl batch-download <series>` | Download multiple episodes |
| `beacon-dl info <episode>` | Show episode details (resolutions, subtitles) |
| `beacon-dl check-new` | Check for new episodes |
| `beacon-dl history` | Show download history |
| `beacon-dl config` | Show current configuration |
| `beacon-dl verify` | Verify downloaded files |
| `beacon-dl rename` | Rename files to current schema |
| `beacon-dl clear-history` | Clear download history database |

### Examples

```bash
# Browse content
beacon-dl list-series
beacon-dl list-episodes campaign-4
beacon-dl search "dragon" --series campaign-4
beacon-dl info c4-e007-episode-title

# Download
beacon-dl --series exu-calamity              # Latest from specific series
beacon-dl batch-download campaign-4 --start 1 --end 5   # Episodes 1-5

# Maintenance
beacon-dl config                             # Show current settings
beacon-dl history --limit 50
beacon-dl verify --full                      # SHA256 verification
beacon-dl rename --execute                   # Apply naming updates
beacon-dl clear-history --force              # Clear history database
```

## Authentication

```bash
# Command line
beacon-dl -u user@example.com -p yourpassword

# Environment variables
export BEACON_USERNAME=user@example.com
export BEACON_PASSWORD=yourpassword
beacon-dl
```

## Configuration

Settings can be set via environment variables or a `.env` file.

| Variable | Default | Description |
|----------|---------|-------------|
| `BEACON_USERNAME` | - | Account email |
| `BEACON_PASSWORD` | - | Account password |
| `PREFERRED_RESOLUTION` | 1080p | Quality (720p, 1080p, 2160p) |
| `CONTAINER_FORMAT` | mkv | Output format (mkv, mp4) |
| `SOURCE_TYPE` | WEB-DL | Source tag for scene-style naming |
| `RELEASE_GROUP` | Pawsty | Release group tag for scene-style naming |
| `DOWNLOAD_PATH` | `.` | Download directory; created at point of use if missing |
| `COOKIE_PATH` | `beacon_cookies.txt` | Cookie file path (must end in `.txt`) |
| `HISTORY_DB_PATH` | `.beacon-dl-history.db` | History database path (must end in `.db`) |
| `DEBUG` | false | Verbose output |

Missing target directories do not fail at import time: `--help` and listing
commands work before `DOWNLOAD_PATH` exists, and parents are created at
point of use. Invalid values (wrong suffix, existing file as download dir)
still fail settings validation.

CLI overrides (validated, root or after a subcommand):

| Option | Overrides | Applies to |
|--------|-----------|------------|
| `-c`, `--cookie-path` | `COOKIE_PATH` | all commands that authenticate |
| `-o`, `--output-dir` | `DOWNLOAD_PATH` | `download`, `batch-download` |
| `--history-db-path` | `HISTORY_DB_PATH` | download/history/verify/clear-history/rename/info/batch-download/check-new/config |

```bash
beacon-dl -c /data/beacon_cookies.txt -o /downloads https://beacon.tv/content/c4-e007
beacon-dl download -c /data/beacon_cookies.txt -o /downloads https://beacon.tv/content/c4-e007
beacon-dl --history-db-path /data/.beacon-dl-history.db history
```

## Output Format

```
Critical.Role.S04E07.Episode.Title.1080p.WEB-DL.AAC2.0.H.264.mkv
```

## Docker

The image runs as a non-root user, with `DOWNLOAD_PATH=/downloads`,
`COOKIE_PATH=/data/beacon_cookies.txt`, and
`HISTORY_DB_PATH=/data/.beacon-dl-history.db` preset.

On Linux, host `./downloads` and `./data` must be writable by the container
user (bind mounts shadow the image-owned directories).

```bash
docker build -t beacon-dl .
docker run --rm \
  -e BEACON_USERNAME=... -e BEACON_PASSWORD=... \
  -v ./downloads:/downloads -v ./data:/data \
  beacon-dl
```

## Development

```bash
# Install dev dependencies
uv sync --extra dev

# Run tests
uv run pytest                    # All 427 tests
uv run pytest -m unit            # Unit tests only
uv run pytest -m security        # Security tests
uv run pytest --cov              # With coverage (~74%)

# Lint
uv run ruff check src/ tests/
uv run ruff format src/ tests/
```

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Subtitles fail | Unblock `assets-jpcust.jwpsrv.com` in DNS blocker |
| Auth errors | Check credentials, use `--debug` flag |
| Chromium install fails | Run `playwright install chromium` manually |

## License

MIT
