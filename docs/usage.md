# Pocket Media Manager usage guide

See [Windows setup](../README.md#windows-setup) first. Code layout, stored data,
and configuration are in [design.md](design.md).

## Screens

- **Refresh Library** matches the catalog to your media folder and shows what was
  added and removed. Nothing else finds new files: there is no scan at startup
  and no file watcher. See [Refreshing](#refreshing).
- **Recommend** picks a clip from the whole library.
- **Recommend with Selections** picks only from the top-level folders you tick,
  including everything inside them. Selections are remembered until you change
  or cancel them. Files directly in the media root are not included.
- **Explore** browses the catalog and opens a clip you choose, including clips
  on a cooldown or marked Not for me. Favorites are green and Not for me clips
  are red, each with a text badge.
- **Stream** lists your [Stream folders](#stream-folders) and plays files from
  them, with no catalog, recommendations, or feedback.
- **Address Other Feedback** and **Reset Library** are under
  [Maintenance](#maintenance).

Actions that need a catalog are hidden until one exists. The player (VLC at
first) and folder selections are shared by all your devices.

## Feedback

Opening a clip shows its feedback screen. Only one clip can await feedback, and
it must be closed before you use other screens. It survives restarts and moves
with you to another device without reopening the player. If playback failed or
you were only testing a file, choose No feedback.

| Choice | Effect on recommendations |
| --- | --- |
| Enjoyed it | Lasting 25% boost per response, up to five. Also removes one Less often count. The clip is less likely to repeat for the next 24 hours, but not blocked. |
| Too soon | Paused for 5 days. |
| Not in the mood | Paused for 3 days. |
| Less often | Halves the clip's chances each time, until reduced by Enjoyed it or cleared with Restore normal frequency. |
| Not for me | Never recommended until you choose Allow recommendations again. Removes Favorite, which is not restored automatically. |
| No feedback | No rating. |
| Something Else | Flags the file for Remake, Fix, or Trim, and hides it from recommendations and Explore until addressed. |

**Favorite** is separate: it makes a clip four times as likely, saves
immediately, and does not close the feedback screen. **Restore normal
frequency** and **Allow recommendations again** work the same way and appear when
they apply. To undo a lasting choice later, open the clip through Explore.

Pauses start when you respond, apply on every device, and include Favorites.
They leave no lasting penalty. Any opened clip is also briefly less likely to
repeat for five minutes. These are chances, not guarantees. If nothing is
eligible, the app says so instead of overriding your responses.

### Recently added and edited files

New files would rarely come up by chance in a large library, so about one
recommendation in four is drawn only from recent clips. Nothing on screen marks
these picks.

- **Recent** means created or modified in the last 30 days, whichever is later.
  An edited version saved over the original counts and keeps its feedback
  history. Anything else that rewrites a file, such as editing tags, counts too.
- **Priority ends once you open the clip**, from a recommendation or Explore.
  Not in the mood and a failed player launch do not use it up. Editing the file
  again starts a new 30 days.
- The newest clips get up to three times the weight, fading to normal at 30
  days. Favorite, Enjoyed it, and Less often still count.
- Pauses, exclusions, and folder selections apply first. With no recent clips
  left, every pick is a normal one.

A new filename needs Refresh Library before it can be recommended; a replacement
under the same name does not.

## Using several devices

One page controls the app. The first page takes control automatically; other
tabs and devices show **Take Control**. Taking control waits for any save or
player launch in progress, then the old page stops working on its next request.
Control never times out, and closing a page does not release it, so just take
control on the next one. Refreshing may also require it.

VLC playback already in progress keeps working when control moves.

## Files and identity

The app recognizes a clip by its folder and filename. Replacing or editing a
file under the same name keeps its preferences, history, and any Something Else
flag. Renaming or moving it creates a new clip with no history.

### Refreshing

Refresh Library adds new files and **deletes the record of every file it cannot
find**, including its preferences, flags, and history. Media files are never
deleted. A renamed or moved file therefore appears as one removed and one added.

- When replacing a file with an edited version, put the new one in place
  **before** refreshing. Refreshing while the file is missing erases its history,
  and it starts fresh when it returns.
- If more than 10% of the catalog is missing, the app changes nothing and asks
  first, since a drive or folder may be disconnected. An unreadable folder stops
  the refresh, also without changes.
- A backup is saved before anything is deleted.

The app never changes media files. Playback addresses stay the same across
restarts, for example `http://<PC>:8787/media/Anime/clip.mp4`. The app does not
transcode, save playback positions, or track whether you finished a clip.

## Stream folders

Stream shows one card per folder in `POCKET_MEDIA_MANAGER_STREAM_FOLDER`, in the
order listed and named after the folder. `_stream` is only the default. Separate
folders with `|`, then run `restart-server.cmd`:

```text
POCKET_MEDIA_MANAGER_STREAM_FOLDER=_stream|D:\Shows|F:\Courses
```

A plain name means a folder inside your media directory. A full path can be
anywhere else, including another drive. The server does not start, and logs why,
if two folders have the same name (ignoring case), overlap each other, or contain
the media directory, or if one is a whole drive or overlaps this repository. A
missing folder or disconnected drive only shows as unavailable when you open it.

Folders inside the media directory are left out of the library, so changing the
list affects the next Refresh Library:

- **Adding a folder that is already in your library deletes its clips' records**,
  including favorites and feedback. The app asks first only above the usual 10%.
- Removing a folder from the list adds its files to the library, where they can be
  recommended.

Folders outside the media directory never affect the library.

## Maintenance

- **Address Other Feedback** lists files flagged Remake, Fix, or Trim. Marking
  one addressed makes it eligible again. Editing the file or refreshing does not
  clear the flag.
- **Reset Library** clears the catalog, all feedback and history, and your
  player and folder choices. It saves a backup first and never deletes media
  files. Refresh Library rebuilds the catalog.

## Storage and backups

```text
<repository>\data\
  pocket-media.sqlite3
  backups\
```

Git ignores this folder, so deleting the checkout or running `git clean -x`
permanently removes the database and every backup. Copy it elsewhere first, and
take it with you when replacing a checkout. While the server runs, open the
database only on the Windows PC, not over the network share.

The app makes one verified backup per UTC day while running, plus one before
each reset or refresh that deletes records, and keeps the latest seven.

**To restore:** stop the server, rename the whole `data` folder, create a new
`data` folder, and copy a backup into it as `pocket-media.sqlite3`. Start the
server, check your library, and only then delete the renamed folder.

**To start over:** stop the server, move `data` aside, start the server, and
choose Refresh Library. Do the same if the app reports an unsupported database
version; older versions are not converted.

**To use a different media directory:** move `data` aside too, or the first
refresh will offer to delete the records of every clip that is not there.
