# Design

Pocket Media Manager is one independently runnable Python web app. A Windows
user-logon task runs it in the user's desktop session with normal privileges.
The browser provides the interface; server-side code scans the local library,
launches players, and commits feedback to SQLite.

## Code responsibilities

| Location | Responsibility |
| --- | --- |
| `__main__.py` | Small `python -m pocket_media_manager` entry point. |
| `app.py` | Assemble routes, request protections, ownership, startup/shutdown, and server CLI. |
| `config.py`, `env.py` | Frozen validated settings and literal `.env` parsing. |
| `api.py` | Translate HTTP requests into app operations. |
| `service.py` | Coordinate recommendations, shared choices, and pending feedback. |
| `presentation.py`, `static/` | Server-rendered HTML, styles, and browser navigation. |
| `playback.py` | mpv launch and stable path-based VLC links. |
| `storage.py` | SQLite transactions, scans, verification, and backups. |
| `recommender.py` | Recommendation eligibility, weights, and the share of picks for recent files. |
| `controller.py` | Explicit per-page control with no expiry. |
| `process_lock.py` | OS-released lifetime guard for the app's data folder. |
| `logging_setup.py`, `errors.py` | Bounded logs and consistent request errors. |
| `scripts/` | PowerShell setup, foreground/background launch, tasks, and restart. |
| `tests/` | Behavior tests. `test_common.py` covers modules shared with the sibling apps. |

The browser shell keeps a random page ID and server-issued token in memory.
Internal links and forms fetch server-rendered pages into the same document,
keeping control through navigation. A duplicate tab or refresh creates a new
identity.

Ordinary HTML and JSON requests have a 12-second deadline, including response
bodies. A timeout releases the busy indicator and reports an uncertain save
instead of retrying it automatically. This deadline does not expire ownership;
VLC media streaming keeps its own lifetime.

A shared asynchronous gate admits one protected request or control transfer
at a time. Takeover waits for an admitted operation to finish, then invalidates
the old token. SQLite still independently protects transactions and resolves
conflicting or repeated feedback safely. A process guard is acquired before
initialization or scanning, preventing a second app server on the same data,
even when configured on a different port.

These files are kept byte-identical in all four Pocket apps, so change them in
every app or not at all: `controller.py`, `env.py`, `errors.py`, `health.py`,
`logging_setup.py`, `process_lock.py`, `scripts/*.ps1` except `app-settings.ps1`,
`restart-server.cmd`, and `tests/test_common.py`.

## HTTP interface

Only the app's own pages use these routes; there is no API for other programs.
Pages are HTML, and saves redirect to the next page. `POST /settings/player` and
`POST /stream/play` return JSON to `app.js`. Errors are HTML or JSON depending on
the `Accept` header, with JSON shaped as
`{"ok":false,"error":{"code":"...","message":"..."}}`.

Normal requests need `X-Page-Id` and the `X-Controller-Token` issued by
`POST /api/controller/claim` or `/takeover`. While a clip awaits feedback, other
operations return 409 `feedback_required`, or redirect to the feedback page.
`/health`, static assets, `/media/{relative_path}`, and
`/stream-media/{folder}/{path}` need no ownership. GET requests never select,
launch, or scan clips.

## Catalog and stored state

The database (schema 3) lives with its backups in the repository's gitignored
`data/` folder. Other schema versions are rejected; there is no migration.
`Settings.data_root` has no default, which keeps tests away from real data.

| Table | Stored data |
| --- | --- |
| `media` | `relative_path` primary key, `available`, `favorite`, `less_often_count`, `not_for_me`, nullable `other_feedback` (Remake/Fix/Trim). |
| `encounters` | UUID `id`, `media_path` reference, `selected_at`, nullable `feedback`, `closed_at`, `return_path`, `launch_status`. |
| `settings` | Shared player and folder choices, and backup bookkeeping. |

Paths use forward separators. A scan keeps the first catalogued spelling when
only Windows casing changes; case-sensitive development filesystems keep
distinct paths distinct.

An encounter is created before the player opens; null feedback and closure time
mean pending, and only one can be pending. A requested launch is not a completed
viewing. Feedback and its media changes commit together, so repeating a request
never counts twice, and a different response to a closed encounter is rejected.
Favorite and restore toggles save without closing it. Times are UTC, and
cooldowns and enjoyment history are derived from encounters.

Recent-file priority needs no stored state. Each recommendation reads the
candidates' file dates and takes the later of creation and modification: copying
a file in keeps its old modification date, while replacing one can keep its old
creation date. Future dates are ignored. Priority ends at the first requested
launch selected after that date whose response is not Not in the mood. A fixed
share of picks, rather than a larger weight, keeps the effect predictable
whatever the library size. The window, share, boost, and cooldown lengths are
constants at the top of `recommender.py`.

Startup initializes storage without scanning. A refresh walks the whole tree
before changing anything, then adds and deletes records in one transaction;
encounters are deleted with their media record. Above `CONFIRM_REMOVAL_SHARE` it
saves nothing until confirmed. `available` becomes 0 only when a picked file turns
out to be missing, which hides it until the next refresh.
Backups use SQLite's backup API, pass an integrity check, and are published
atomically; checks run at startup and hourly. Home decides which actions to show
from table emptiness, not eligibility or task counts.

VLC media addresses are derived from the configured origin and URL-encoded
media-root relative path: `/media/{relative_path}`. Stream files are
served without cataloguing them. Those inside the media root use the same
address; those elsewhere use `/stream-media/{folder name}/{path}`, which is why
Stream folder names must differ. mpv opens the local Windows path. File serving
is restricted to supported media types inside the media root or a configured
Stream folder, and excludes linked paths.

## Interface conventions

The app uses a single dark theme. Every colour is a named variable at the top
of `static/styles.css`, so palette changes happen in one place. Screens share
one card and button vocabulary, so meaning stays consistent:

- **Blue** (`--accent`) marks the main action or a chosen item: the single
  primary button per screen, the Recommend card, selected folders, and folder
  cards. **Green** means Favorite and **red** means Not for me; neither is used
  for anything else. Filled red is reserved for a final destructive confirm.
- Buttons are neutral (dark grey) by default. `primary` is used at most once per
  screen; `quiet` is text-only for low-stakes exits such as No feedback or
  Cancel; `pill` is the compact Home/Back style in the sticky toolbar;
  `compact` is for secondary utilities such as the Maintenance group.
- Lists of things to open, play, or pick are cards (`explore-card`), built by
  the shared helpers in `presentation.py`.
- Buttons, cards, and breadcrumbs glow in their own colour (`--glow`) as soon
  as a finger or primary mouse button presses them. The highlight stays while
  held, then fades over 0.32s on release; a cancelled touch clears it. Keyboard
  activation also plays the glow. Navigation never waits for the effect, so a
  fast screen change can cut the fade short. Reduce Motion uses a static
  highlight instead.

## Configuration

Settings load from the root `.env`, then real environment values override it.
Quoted Windows backslashes stay literal. Invalid paths, ports, or values stop
startup with a logged explanation.

| Variable | Meaning / default |
| --- | --- |
| `POCKET_MEDIA_MANAGER_MEDIA_ROOT` | Required existing absolute media directory outside the repository. |
| `POCKET_MEDIA_MANAGER_HOST` | Listener address, `0.0.0.0`. |
| `POCKET_MEDIA_MANAGER_PORT` | TCP port, `8787`. |
| `POCKET_MEDIA_MANAGER_PUBLIC_BASE_URL` | LAN HTTP(S) origin used by VLC; defaults to loopback and the configured port. |
| `POCKET_MEDIA_MANAGER_STREAM_FOLDER` | Stream folders separated by `\|`, `_stream`. A plain name is inside the media root; a full path can be anywhere. See [Stream folders](usage.md#stream-folders). |
| `POCKET_MEDIA_MANAGER_SUPPORTED_EXTENSIONS` | `.mp4,.mkv,.mov,.avi,.webm,.ts`. |
| `POCKET_MEDIA_MANAGER_MPV_PATH` | mpv executable name or path, `mpv`. |

The listener accepts loopback/private-network peers, validates local Host
headers, and rejects cross-origin browser requests. Every mutation requires a
matching Origin; proxy headers are not trusted. These checks serve a single
user on a trusted home LAN. Ownership controls which page operates the app;
it is not an account system.

Startup and runtime errors share repository `logs/server.log`, rotated at
5 MiB with three old files. The scheduled launch uses `pythonw.exe` directly,
so closing a setup terminal has no effect on the server. Foreground launch
shows logs and supports deliberate development reload. Task Scheduler tracks
the server itself; stop/restart does not launch a detached server process.
