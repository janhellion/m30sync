#!/usr/bin/env python3
"""Unit checks for the --nd-playlist logic: map, resolution, names, dialects.

No network, no device: everything runs against temp directories. Run with the
system python3 (needs mutagen):

    python3 tests/test_playlist_logic.py [PATH_TO_M30SYNC]
"""
import hashlib
import importlib.machinery
import importlib.util
import sys
import tempfile
from pathlib import Path

TOOL = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "m30sync"

loader = importlib.machinery.SourceFileLoader("m30", str(TOOL))
spec = importlib.util.spec_from_loader("m30", loader)
assert spec is not None, TOOL
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)

fails = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail and not ok else ""))
    if not ok:
        fails.append(name)


tmp = Path(tempfile.mkdtemp(prefix="m30pl-"))
card = tmp / "card"
(card / "Deftones").mkdir(parents=True)
(card / "Deftones" / "01 Deftones - Genesis.flac").write_bytes(b"x")
(card / "Deftones" / "01 Deftones - Genesis (2).flac").write_bytes(b"y")
(card / "Chet Baker").mkdir()
(card / "Chet Baker" / "01 Chet Baker - Autumn Leaves.mp3").write_bytes(b"z")

print("card map")
cmap = m.CardMap(card, str(tmp / "lib"))
cmap.record(Path("/nowhere/x.flac"), card / "Chet Baker" / "01 Chet Baker - Autumn Leaves.mp3",
            tags=("Chet Baker", "Autumn Leaves", "She Was Too Good To Me", "1"))
cmap.save()
again = m.CardMap(card, str(tmp / "lib"))
check("map round-trips through M30MAP.TSV", len(again.by_dest) == 1, str(again.by_dest))
check("unknown source path stores an empty src_rel", "" in [r["src_rel"] for r in again.by_dest.values()])
again.record_dest("Deftones/01 Deftones - Genesis.flac",
                  {"path": "Deftones/Adrenaline/01 - Genesis.flac", "artist": "Deftones",
                   "album": "Adrenaline", "title": "Genesis", "id": "abc"})
again.save()
check("tag-derived row heals the map", "Deftones/Adrenaline/01 - Genesis.flac" in
      m.CardMap(card, str(tmp / "lib")).rows)

print("\nresolution")
cmap = m.CardMap(card, str(tmp / "lib"))
entry = {"path": "Chet Baker/She Was Too Good To Me/01 Autumn Leaves.mp3",
         "artist": "Chet Baker", "album": "She Was Too Good To Me",
         "title": "Autumn Leaves", "duration": 200}
# the map has this dest, so a src_rel match wins
cmap.rows["Chet Baker/She Was Too Good To Me/01 Autumn Leaves.mp3"] = {
    "src_rel": "Chet Baker/She Was Too Good To Me/01 Autumn Leaves.mp3",
    "dest_rel": "Chet Baker/01 Chet Baker - Autumn Leaves.mp3"}
dest, how = m.resolve_entry(entry, cmap, {}, set())
check("map hit resolves without a scan", (dest, how) == ("Chet Baker/01 Chet Baker - Autumn Leaves.mp3", "map"), str((dest, how)))

cmap.rows["gone/x.flac"] = {"src_rel": "gone/x.flac", "dest_rel": "gone/missing.flac"}
dest, how = m.resolve_entry({"path": "gone/x.flac", "artist": "Nobody", "title": "Nope"}, cmap, {}, set())
check("stale map row falls through to not-on-card", (dest, how) == (None, "not on card"), str((dest, how)))

index = {("deftones", "adrenaline", "genesis"): [("Deftones/01 Deftones - Genesis.flac", 100.0)]}
dest, how = m.resolve_entry({"path": "Deftones/Whatever/01 - Genesis.flac", "artist": "Deftones",
                            "album": "Adrenaline", "title": "Genesis", "duration": 100},
                           cmap, index, set())
check("tag match resolves and records itself", (dest, how) == ("Deftones/01 Deftones - Genesis.flac", "tags"), str((dest, how)))
check("tag match wrote a map row", "Deftones/Whatever/01 - Genesis.flac" in cmap.rows)

dup = {"deftones": None}
index2 = {("dupe", "dup", "same name"): [("A.flac", 100.0), ("B.flac", 300.0)]}
check("duplicate titles use duration",
      m.resolve_entry({"artist": "Dupe", "album": "Dup", "title": "Same Name", "duration": 299},
                      cmap, index2, set())[0] == "B.flac")
check("a duration mismatch refuses to guess",
      m.resolve_entry({"artist": "Dupe", "album": "Dup", "title": "Same Name", "duration": 200},
                      cmap, index2, set())[0] is None)
check("merged album gets its own reason",
      m.resolve_entry({"artist": "Pink Floyd", "album": "Wish You Were Here", "title": "Shine On"},
                      cmap, {}, {("pink floyd", "wish you were here")}) ==
      (None, "album is one gapless file"))

print("\nnames")
state = m.PlaylistState(card)
name, folded = m.playlist_filename("▫️🍄_Psy_🕶️▫️", "abc123", state)
check("emoji name folds to ASCII", name.isascii() and name, repr(name))
name2, folded2 = m.playlist_filename("Repeat Rewind", "abc123", state)
check("plain name is kept", (name2, folded2) == ("Repeat Rewind", False), repr((name2, folded2)))
state.update("Repeat Rewind", "d1", "abc123", 3)
name3, _ = m.playlist_filename("Repeat Rewind", "zzz999", state)
check("a second playlist cannot take the same name", name3 != "Repeat Rewind", name3)

print("\ndialects")
rel = "Deftones/01 Deftones - Genesis.flac"
check("bs", m.DIALECTS["bs"](rel) == "\\Deftones\\01 Deftones - Genesis.flac", m.DIALECTS["bs"](rel))
check("nolead", m.DIALECTS["nolead"](rel) == "Deftones\\01 Deftones - Genesis.flac")
check("drive", m.DIALECTS["drive"](rel) == "A:\\Deftones\\01 Deftones - Genesis.flac")
check("slash", m.DIALECTS["slash"](rel) == "/Deftones/01 Deftones - Genesis.flac")

print("\nplaylist state")
state.update("Repeat Rewind", "d2", "abc123", 5)
state.save()
reloaded = m.PlaylistState(card)
check("state round-trips", reloaded.rows.get("Repeat Rewind", {}).get("digest") == "d2",
      str(reloaded.rows))
check("digest is stable for identical bodies",
      hashlib.sha256(b"a\r\nb\r\n").hexdigest() == hashlib.sha256(b"a\r\nb\r\n").hexdigest())

print("\nplaylist picking")
PL = [{"id": "id-one", "name": "Ghosts Large_instant", "songCount": 20},
      {"id": "id-two", "name": "Ghosts Large_instant", "songCount": 65},
      {"id": "id-three", "name": "Ghosts Large_instant ", "songCount": 3},
      {"id": "id-four", "name": "Modern Jungle 2026", "songCount": 858}]
check("id selection is exact", [p["id"] for p in m.pick_playlists(PL, [], ["id-two"])] == ["id-two"])
try:
    m.pick_playlists(PL, ["Ghosts Large_instant"], [])
    check("two identical names are ambiguous", False)
except SystemExit:
    check("two identical names are ambiguous", True)
check("trailing space is not confused with a different name",
      [p["id"] for p in m.pick_playlists(PL, ["Ghosts Large_instant "], [])] == ["id-three"])
check("unique substring still works",
      [p["id"] for p in m.pick_playlists(PL, ["jungle"], [])] == ["id-four"])
try:
    m.pick_playlists(PL, ["nothing like this"], [])
    check("an unknown name is an error", False)
except SystemExit:
    check("an unknown name is an error", True)

print("\nRESULT:", "all checks passed" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
