# m30sync

Transfer music to a **Mechen M30** (or any Actions Semiconductor-based portable player) with minimal metadata — stripping the 30+ MusicBrainz tag fields that cause these chipsets to show "No Artist" / "No Album".

## Quick start

```bash
# Copy a directory of music to the M30 (prompts for gapless merge)
m30sync /path/to/music/Album/

# Dry-run: see what would happen
m30sync -n ~/Music/SomeAlbum/

# Upload a playlist as a folder on the M30
m30sync ~/Music/MyFaves.m3u

# Force gapless merge without prompt
m30sync --gapless /path/to/album/

# Skip gapless prompt, copy individual files
m30sync --no-gapless /path/to/album/

# Just delete the device's database (after manual copies)
m30sync --clean

# Create 'Artist - Album' subdirectories
m30sync --album-dirs /path/to/album/   # 'Artist - Album/' folders (alias for --layout album-flat)
m30sync --layout artist /path/         # loose 'Artist/' folders instead of the default 'Artist/Album/'
```

After the transfer, **unplug and replug the M30** so it rebuilds its MUSIC.LIB database from the clean tags.

## Features

### Tag stripping
Reduces each file to the 6 tags the Actions chipset can actually parse:
`TITLE`, `ARTIST`, `ALBUM`, `TRACKNUMBER`, `GENRE` (single value), `DATE` (4-digit)

### Gapless albums
When you point `m30sync` at a directory with multiple tracks, it asks if you want to **merge them into a single gapless FLAC**. This is the only reliable fix for the gap between tracks on this chipset — the ATJ DSP can't decode two files without a pause, but a single merged file plays continuously.

The merged file gets:
- 6 clean tags from the most common values
- An embedded **CUE sheet** with chapter markers for each original track (the M30 supports CUE-based navigation)

Use `--gapless` to skip the prompt, or `--no-gapless` to keep individual tracks.

### Playlists from Navidrome

The player has a real playlist feature: `playlist.ap` builds `M3U.LIB` at the end of every
"filelist update", and each entry is a pointer to a track already in `MUSIC.LIB`. So a playlist is
just a text file of card-relative paths plus tracks that are already there.

```bash
m30sync --nd-list                      # 364 playlists, 134  Jazz Classics
m30sync --nd-playlist "Jazz Classics"  # copy what's missing, then build Playlists/Jazz Classics/
m30sync --nd-playlist "Jazz Classics" --nd-no-folder   # .m3u only, no playable folder
m30sync --nd-playlist-all --nd-limit 500
```

- **A named playlist produces a numbered folder**, because that is the only thing the player will
  actually play in order: the `.m3u` is indexed into `M3U.LIB` but no screen ever lists it, and
  `USERPLn.PL` entries written from that index come back "No songs found" (see
  `references/userpl-playlists.md`). Tracks land in `Playlists/<name>/001 …` so the player's
  alphabetical file order *is* the playlist order. `--nd-no-folder` writes the `.m3u` alone.

- **Missing tracks are copied by default** for a playlist you name — adding a playlist without its
  music produces a playlist that resolves to nothing. `--nd-copy-missing` is therefore only needed
  with `--nd-playlist-all` (which would otherwise pull the whole library), and `--nd-no-copy` goes
  back to writing the `.m3u` alone. Free space is checked first and the size is printed before the
  copy starts.

- Paths are written as `\Artist\Album\01 Artist - Title.flac` with CRLF endings — a bare path list,
  no `#EXTM3U`/`#EXTINF`, because those strings exist nowhere in the firmware.
- `--nd-dialect bs|nolead|drive|slash` switches the path style if a firmware build wants another.
- The firmware keeps **4,000 entries per playlist** (stock and patched), so `--nd-limit` defaults
  to 3,900 and says so when it truncates.
- Playlists are indexed on the next unplug; `MUSIC.LIB` is left alone, so there is no tag rescan.
- Credentials come from `~/.config/navidrome_secret` (`NAVIDROME_PASS=…`) or
  `~/.config/m30sync/navidrome.conf` (`URL=`, `USER=`, `LIBRARY=`) or `NAVIDROME_*` env vars.

Copies are recorded in `M30MAP.TSV` in the card root (source path → card path). Destination names
are derived — track prefix, ASCII folding, `(2)` collision counters — so they cannot be recomputed
later; the map is what lets a playlist find a track that was copied weeks ago. Tracks that predate
the map are matched by their own tags (artist, album, title, duration) and then written into it.

### Playlist as a folder (legacy)

Passing an `.m3u`/`.m3u8` file as a source still copies the referenced tracks into a folder named
after the playlist. That is a folder, not a playlist: playback order is alphabetical by filename.
Use `--nd-playlist` when you want the device's own playlist list.

### Filename standardisation
Files are named `NN Artist - Title.ext` (multi-disc: `1-01 …`) because the M30 sorts a folder
alphabetically by filename and ignores `TRACKNUMBER`. Accents are folded to ASCII so FAT sorting
and the ATJ parser agree.

### Database cleanup
After transfer, prompts to delete `MUSIC.LIB` / `ALBUM.PIC` so the M30 rescans and builds a fresh library from the clean tags.

## Why

Actions Semiconductor chipsets (Mechen M30, D-Wave, AK1025, and countless Chinese portable players) use a proprietary MUSIC.LIB database. Their parser is fragile:

- **Tag bloat**: 30+ Picard fields cause the parser to skip the entire tag block → "No Artist"
- **Multivalue genres**: Semicolons are not parsed
- **Case sensitivity**: Mixed-case tags confuse the parser
- **Gapless**: The DSP can't preload two files — only a single merged file plays without a gap

## Files

| File | Description |
|---|---|
| `m30sync` | Main tool — copy, strip, merge gapless, playlist upload |
| `m30_tag_fix.py` | Standalone: strip tags in-place without copying |

## Dependencies

- Python 3 with **mutagen** (ships with Picard; `pip install mutagen` otherwise)
- **ffmpeg** (for gapless merge only)
- M30 mounted at `/run/media/janhellion/MECHEN M30` (adjust `M30_MOUNT` in script if needed)

## Install

```bash
chmod +x m30sync m30_tag_fix.py
cp m30sync m30_tag_fix.py ~/.local/bin/
```
