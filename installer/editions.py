"""The game discs the port supports (editions/ in the repository, payload/project/editions in the installer).

Each editions/<name>/ folder holds disc.json (the disc's name, media ID, region and languages) and xex.sha256 (the
SHA-256 of its default.xex and default_mp.xex). A disc is supported only when its media ID is listed AND its
default.xex has the listed hash: the port's hooks are mapped for that exact executable (editions/README.md). Shared by
the installer (which disc is this?) and the launcher (which languages does the installed game have?).
"""
import hashlib
import json
import struct
from pathlib import Path

# The game's languages: the disc's folder name, the launcher's code for it and the game's XLanguage id
# (--user_language).
LANGUAGES = {
    "English": ("english", "en", 1),
    "Japanese": ("japanese", "ja", 2),
    "German": ("german", "de", 3),
    "French": ("french", "fr", 4),
    "Spanish": ("spanish", "es", 5),
    "Italian": ("italian", "it", 6),
}


def language_code(name):
    return LANGUAGES[name][1] if name in LANGUAGES else "en"


def language_id(name):
    return LANGUAGES[name][2] if name in LANGUAGES else 1


class Edition:
    def __init__(self, folder: Path):
        info = json.loads((folder / "disc.json").read_text(encoding="utf-8"))
        self.id = folder.name
        self.name = info["name"]
        self.media_id = info["media_id"].upper()
        self.region = info.get("region", "")
        self.languages = [n for n in info["languages"] if n in LANGUAGES]
        self.hashes = {}
        for line in (folder / "xex.sha256").read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) == 2:
                self.hashes[parts[1].lower()] = parts[0].lower()

    @property
    def codes(self):
        return [language_code(n) for n in self.languages]

    def __repr__(self):
        return f"Edition({self.id}, {self.media_id})"


def load(folders):
    """The editions in the first of these folders that has any."""
    for folder in folders:
        folder = Path(folder)
        if folder.is_dir():
            found = []
            for sub in sorted(folder.iterdir()):
                if (sub / "disc.json").is_file() and (sub / "xex.sha256").is_file():
                    try:
                        found.append(Edition(sub))
                    except (OSError, ValueError, KeyError):
                        pass
            if found:
                return found
    return []


def media_id(xex: bytes):
    """The media ID in a default.xex's execution info (XEX2 optional header 0x40006), as 8 hex digits, or None."""
    if xex[:4] != b"XEX2" or len(xex) < 24:
        return None
    count = struct.unpack_from(">I", xex, 0x14)[0]
    for i in range(min(count, 64)):
        key, val = struct.unpack_from(">II", xex, 24 + i * 8)
        if key == 0x40006 and val + 4 <= len(xex):
            return f"{struct.unpack_from('>I', xex, val)[0]:08X}"
    return None


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Disc:
    """What a chosen disc image or game folder is. edition: the supported edition it matches (None: not supported);
    media_id: from its default.xex; mp: True (default_mp.xex matches the edition), False (it's another build),
    None (there's none)."""

    def __init__(self, edition, media_id_, mp):
        self.edition, self.media_id, self.mp = edition, media_id_, mp


def identify(editions, sp_xex: bytes, mp_xex=None):
    mid = media_id(sp_xex)
    digest = sha256(sp_xex)
    edition = next((e for e in editions if e.media_id == mid and e.hashes.get("default.xex") == digest), None)
    mp = None
    if mp_xex is not None:
        mp = bool(edition) and edition.hashes.get("default_mp.xex") == sha256(mp_xex)
    return Disc(edition, mid, mp)


def installer_codes(editions):
    """The installer's languages: every language of a supported disc, in the launcher's order."""
    codes = {c for e in editions for c in e.codes}
    return [c for c in ("en", "fr", "it", "de", "es", "ja") if c in codes]
