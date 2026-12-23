"""Import a PS3 save of the game (from RPCS3 or a PS3) into this port: the profile only.

The PS3 game keeps the player's progress (missions finished, on which difficulty, unlocks) and settings in two
profile files, GPAD0_SP.PRF and GPAD0_CM.PRF, laid out the same as the 360's own profile files (63E83FFE and
63E83FFF), so once decrypted they are copied as they are. The checkpoint, SAVEGAME.SVG, isn't imported: it holds the
level scripts' state, and the PS3's scripts are a different build (larger, laid out differently), so the 360 game
refuses it ("Save game used different script files") and would misbehave if made to take it (user, 20 Dec).

A PS3's saves are encrypted by its save data system; RPCS3's can be unencrypted, and are then taken as they are, with
no key (user, 22 Dec). Decrypting takes this game's secure file ID (below; the same on every region's disc) and the
PS3's save data system key, which this project doesn't ship: the player supplies it (user, 20 Dec). The method follows the open-source PARAM.PFD tools (pfdtool,
Apollo Save Tool): each file's key is stored in PARAM.PFD, encrypted with the system key, and each file is checked
against its HMAC-SHA1 there before it's used.

Pure Python (a small AES-128 below), so the launcher needs nothing more; the files are under a kilobyte each.
"""

import hashlib
import hmac
import json
import re
import struct
import time
import zipfile
from pathlib import Path

# The game's secure file ID: BLUS30198, BLUS30199, BLES00406, BLES00411, BLJM60137 and BLKS20088 alike.
SECURE_FILE_ID = bytes([0xD0] * 16)

# PS3 profile file -> the 360 game's, in <user data>\<title id>\profile\<name>\.
PROFILE_FILES = (("GPAD0_SP.PRF", "63E83FFE"),   # single player: progress, difficulty, settings
                 ("GPAD0_CM.PRF", "63E83FFF"))   # controls
TITLE_ID = "415607FF"
PROFILE_NAME = "User"  # the SDK's single-player profile name


class ImportError_(Exception):
    """A save that can't be imported; the message says why, for the player."""

    def __init__(self, reason, **fields):
        super().__init__(reason)
        self.reason = reason
        self.fields = fields


# --- AES-128 (FIPS-197), encryption and decryption of single blocks --------------------------------------------------

def _xtime(a):
    return ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else a << 1


def _mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xtime(a)
        b >>= 1
    return r


def _make_sbox():
    sbox = [0] * 256
    p = q = 1
    while True:
        p = p ^ _xtime(p)                     # p *= 3
        q ^= q << 1                           # q /= 3
        q ^= q << 2
        q ^= q << 4
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        x = q ^ (q << 1 | q >> 7) ^ (q << 2 | q >> 6) ^ (q << 3 | q >> 5) ^ (q << 4 | q >> 4)
        sbox[p] = (x ^ 0x63) & 0xFF
        if p == 1:
            break
    sbox[0] = 0x63
    return sbox


_SBOX = _make_sbox()
_INV_SBOX = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i


def _expand_key(key):
    if len(key) != 16:
        raise ValueError("AES-128 needs a 16-byte key")
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    rcon = 1
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = [_SBOX[b] for b in t[1:] + t[:1]]
            t[0] ^= rcon
            rcon = _xtime(rcon)
        w.append([a ^ b for a, b in zip(w[i - 4], t)])
    return [sum(w[r * 4:r * 4 + 4], []) for r in range(11)]  # 11 round keys of 16 bytes, column-major


def _add(s, k):
    return [a ^ b for a, b in zip(s, k)]


def _shift_rows(s, inverse=False):
    out = [0] * 16
    for c in range(4):
        for r in range(4):
            src = (c + r) % 4 if not inverse else (c - r) % 4
            out[c * 4 + r] = s[src * 4 + r]
    return out


def _mix_columns(s, m):
    out = []
    for c in range(4):
        col = s[c * 4:c * 4 + 4]
        for r in range(4):
            out.append(_mul(col[0], m[(4 - r) % 4]) ^ _mul(col[1], m[(5 - r) % 4]) ^
                       _mul(col[2], m[(6 - r) % 4]) ^ _mul(col[3], m[(7 - r) % 4]))
    return out


_MIX = (2, 3, 1, 1)
_INV_MIX = (14, 11, 13, 9)


def aes_encrypt_block(round_keys, block):
    s = _add(list(block), round_keys[0])
    for r in range(1, 11):
        s = [_SBOX[b] for b in s]
        s = _shift_rows(s)
        if r != 10:
            s = _mix_columns(s, _MIX)
        s = _add(s, round_keys[r])
    return bytes(s)


def aes_decrypt_block(round_keys, block):
    s = _add(list(block), round_keys[10])
    for r in range(9, -1, -1):
        s = _shift_rows(s, inverse=True)
        s = [_INV_SBOX[b] for b in s]
        s = _add(s, round_keys[r])
        if r != 0:
            s = _mix_columns(s, _INV_MIX)
    return bytes(s)


def _xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))


# --- PARAM.PFD ------------------------------------------------------------------------------------------------------

def parse_key(text):
    """The system key as the player typed it: 32 hex digits, spaces, dashes and 0x allowed. None if it isn't one."""
    text = (text or "").strip().lower().replace("0x", "")
    digits = "".join(ch for ch in text if ch not in " -:\t\r\n")
    if len(digits) != 32:
        return None
    try:
        return bytes.fromhex(digits)
    except ValueError:
        return None


# Apollo Save Tool's source, which the player can download (user, 20 Dec): source/pfd_util.c keeps the key in its
# config struct as .syscon_manager_key, masked by XOR with its xor_key array (8 bytes, repeated).
APOLLO_SOURCE_URL = "https://github.com/bucanero/apollo-ps3/blob/master/source/pfd_util.c"


def _c_array(text, name):
    """The bytes of a C array or struct field named `name` ({ 0x.., 0x.., ... })."""
    m = re.search(r"\b" + re.escape(name) + r"\b[^{;]*\{([^}]*)\}", text)
    if not m:
        return None
    return bytes(int(v, 16) for v in re.findall(r"0[xX]([0-9A-Fa-f]{1,2})\b", m.group(1)))


def key_from_apollo_source(text):
    """The key from Apollo's pfd_util.c, unmasked. None if the file doesn't have it."""
    mask, masked = _c_array(text, "xor_key"), _c_array(text, "syscon_manager_key")
    if not mask or not masked or len(masked) != 16:
        return None
    return bytes(b ^ mask[i % len(mask)] for i, b in enumerate(masked))


def _hash_key():
    """The HMAC key of the files' hashes: the secure file ID with four bytes put in."""
    out = bytearray(20)
    j = 0
    for i in range(20):
        if i in (1, 2, 5, 8):
            out[i] = {1: 11, 2: 15, 5: 14, 8: 10}[i]
        else:
            out[i] = SECURE_FILE_ID[j] if j < 16 else 0
            j += 1
    return bytes(out)


def _pfd_entries(pfd):
    """PARAM.PFD's file entries: name -> (encrypted key, the file's hashes, size)."""
    if len(pfd) < 0x78 or struct.unpack(">Q", pfd[0:8])[0] != 0x50464442:  # "PFDB"
        raise ImportError_("not_pfd")
    capacity, _reserved, used = struct.unpack(">QQQ", pfd[0x60:0x78])
    base = 0x60 + 24 + capacity * 8
    entries = {}
    for i in range(used):
        e = pfd[base + i * 272:base + (i + 1) * 272]
        if len(e) < 272:
            raise ImportError_("not_pfd")
        name = e[8:73].split(b"\0", 1)[0].decode("ascii", errors="replace")
        hashes = [e[144 + k * 20:164 + k * 20] for k in range(4)]
        entries[name.upper()] = (e[80:144], hashes, struct.unpack(">Q", e[264:272])[0])
    return entries


def _decrypt_file(system_key, hash_key, entry, data):
    key_enc, _hashes, size = entry
    # The file's key: PARAM.PFD's copy, AES-CBC decrypted with the system key, the hash key's first 16 bytes the IV.
    rk = _expand_key(system_key)
    prev, key = hash_key[:16], b""
    for i in range(0, 64, 16):
        block = key_enc[i:i + 16]
        key += _xor(aes_decrypt_block(rk, block), prev)
        prev = block
    file_rk = _expand_key(key[:16])
    # Each 16-byte block: AES-ECB decrypted, XORed with the block's number (big-endian, 128 bits) encrypted.
    data = data + b"\0" * (-len(data) % 16)
    out = bytearray()
    for n in range(len(data) // 16):
        counter = aes_encrypt_block(file_rk, struct.pack(">QQ", n, 0))
        out += _xor(aes_decrypt_block(file_rk, data[n * 16:n * 16 + 16]), counter)
    return bytes(out[:size])


NEEDED = ("PARAM.PFD",) + tuple(ps3 for ps3, _ in PROFILE_FILES)
MAX_FILE = 4 << 20  # PARAM.PFD and the profiles are a few KB; anything bigger in a zip isn't them


def _save_in_zip(path):
    """The save's files from a zip (read in memory, nothing extracted): the one folder in it holding GPAD0_SP.PRF, at
    any depth. Returns (that folder's name, {upper-case name: data})."""
    try:
        with zipfile.ZipFile(path) as z:
            folders = {}
            for info in z.infolist():
                if info.is_dir():
                    continue
                parts = info.filename.replace("\\", "/").rsplit("/", 1)
                folder, name = (parts[0], parts[1]) if len(parts) == 2 else ("", parts[0])
                folders.setdefault(folder, {})[name.upper()] = info
            found = sorted(f for f, names in folders.items() if "GPAD0_SP.PRF" in names)
            if not found:
                raise ImportError_("no_pfd", folder=Path(path).name)
            if len(found) > 1:
                raise ImportError_("several", folders=", ".join(f.rsplit("/", 1)[-1] or Path(path).name
                                                               for f in found))
            names = folders[found[0]]
            files = {}
            for want in NEEDED:
                info = names.get(want)
                if info is not None and info.file_size <= MAX_FILE:
                    files[want] = z.read(info)
            return (found[0].rsplit("/", 1)[-1] or Path(path).stem), files
    except (OSError, zipfile.BadZipFile, RuntimeError) as e:  # RuntimeError: an encrypted zip
        raise ImportError_("read", error=str(e))


def _save_in_folder(path):
    """The save's files from a folder: the one picked, or the one game save folder inside it (RPCS3's savedata)."""
    def names(folder):
        return {p.name.upper(): p for p in folder.iterdir() if p.is_file()} if folder.is_dir() else {}

    files = names(path)
    if "GPAD0_SP.PRF" not in files:
        found = sorted(sub for sub in (path.iterdir() if path.is_dir() else [])
                       if "GPAD0_SP.PRF" in names(sub))
        if not found:
            raise ImportError_("no_pfd", folder=str(path))
        if len(found) > 1:
            raise ImportError_("several", folders=", ".join(p.name for p in found))
        path, files = found[0], names(found[0])
    try:
        return path.name, {want: files[want].read_bytes() for want in NEEDED if want in files}
    except OSError as e:
        raise ImportError_("read", error=str(e))


def open_save(path):
    """A PS3 save of the game, from a folder, a file in it (PARAM.PFD, GPAD0_SP.PRF), or a .zip of the folder.
    Returns (the save's folder name,
    {upper-case file name: data}). Raises ImportError_."""
    path = Path(path)
    try:
        if path.is_file() and not path.name.upper().endswith((".PFD", ".PRF", ".SVG", ".SFO", ".PNG")):
            if not zipfile.is_zipfile(path):
                raise ImportError_("no_pfd", folder=path.name)
            return _save_in_zip(path)
        return _save_in_folder(path.parent if path.is_file() else path)
    except OSError as e:
        raise ImportError_("read", error=str(e))


def _plain(data):
    """A profile file as the game wrote it, unencrypted: text (set <name> "<value>" lines) before its binary tail."""
    return data.startswith(b"set ")


def needs_key(path):
    """Whether the save's profile files are encrypted, so importing it takes the PS3's save data key. A save from
    RPCS3 can be unencrypted (user, 22 Dec); one from a PS3 is always encrypted. Raises ImportError_."""
    _name, files = open_save(path)
    return any(not _plain(files.get(ps3_name, b"")) for ps3_name, _ in PROFILE_FILES if ps3_name in files)


def read_ps3_profile(path, system_key=None):
    """The PS3 save's profile files, decrypted if they're encrypted. Returns (the save's folder name, {360 file name:
    data}). system_key is only needed for an encrypted save. Raises ImportError_."""
    name, files = open_save(path)
    entries = hash_key = None
    out = {}
    for ps3_name, x360_name in PROFILE_FILES:
        data = files.get(ps3_name)
        if data is None:
            raise ImportError_("missing", file=ps3_name)
        if _plain(data):  # unencrypted (RPCS3): as it is
            out[x360_name] = data
            continue
        if system_key is None:
            raise ImportError_("need_key")
        if entries is None:
            if "PARAM.PFD" not in files:
                raise ImportError_("missing", file="PARAM.PFD")
            entries, hash_key = _pfd_entries(files["PARAM.PFD"]), _hash_key()
        entry = entries.get(ps3_name)
        if entry is None:
            raise ImportError_("missing", file=ps3_name)
        # The file must be the one PARAM.PFD describes, and from this game (the hash key comes from its secure file
        # ID): a save of another game, or a damaged one, fails here, whatever the system key.
        if hmac.new(hash_key, data, hashlib.sha1).digest() not in entry[1]:
            raise ImportError_("not_this_game", file=ps3_name)
        plain = _decrypt_file(system_key, hash_key, entry, data)
        # Anything but the profile's text means a wrong key.
        if not _plain(plain):
            raise ImportError_("wrong_key")
        out[x360_name] = plain
    return name, out


def key_from_file(path):
    """The key from Apollo's pfd_util.c, or from a zip holding it (Apollo's source as GitHub's Download ZIP gives
    it). None if there's no key in it. Raises OSError."""
    path = Path(path)
    if zipfile.is_zipfile(path):
        try:
            with zipfile.ZipFile(path) as z:
                for info in z.infolist():
                    if info.filename.replace("\\", "/").rsplit("/", 1)[-1].lower() == "pfd_util.c" \
                            and info.file_size <= MAX_FILE:
                        key = key_from_apollo_source(z.read(info).decode("utf-8", errors="replace"))
                        if key:
                            return key
        except (zipfile.BadZipFile, RuntimeError) as e:
            raise OSError(str(e))
        return None
    with open(path, encoding="utf-8", errors="replace") as fh:
        return key_from_apollo_source(fh.read(MAX_FILE))


def profile_folder(user_data):
    """Where the game keeps its single-player profile: an existing one if there is (another title ID's or profile
    name's included), else <user data>\\415607FF\\profile\\User."""
    user_data = Path(user_data)
    existing = sorted(p.parent for p in user_data.glob("*/profile/*/63E83FFE"))
    if existing:
        return existing[0]
    return user_data / TITLE_ID / "profile" / PROFILE_NAME


# A record of the import in the user data (user, 20 Dec: a profile from a PS3 save is labelled as one): in the saves
# folder itself, so a backup carries it and a restore of a backup from before the import removes it, as the launcher's
# restore replaces everything there but cache/ and backups/. The game doesn't read it.
MARKER = "ps3_import.json"


def install_profile(files, user_data, save_name=""):
    """Writes the decrypted profile files over the game's, and the import's record. Returns the folder."""
    folder = profile_folder(user_data)
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        tmp = folder / (name + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(folder / name)
    record = {"save": save_name, "time": int(time.time()),
              "profile": folder.relative_to(Path(user_data)).as_posix()}
    (Path(user_data) / MARKER).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return folder


def imported_from(user_data, profile_dir):
    """The import's record ({"save", "time"}) when the profile in profile_dir came from a PS3 save, else None."""
    try:
        record = json.loads((Path(user_data) / MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(record, dict) or not record.get("save"):
        return None
    try:
        if Path(profile_dir).resolve() != (Path(user_data) / str(record.get("profile", ""))).resolve():
            return None
    except OSError:
        return None
    return record
