#!/usr/bin/env python3
"""Audit, prepare and validate Lab Life photos. Metadata values are never printed."""
import argparse
import json
from collections import Counter
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from shutil import copy2, which
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
import unicodedata

from PIL import Image, ImageOps

GALLERY = "assets/img/gallery"
LIMIT = 2560
FORMATS = {".jpg": {"JPEG", "MPO"}, ".jpeg": {"JPEG", "MPO"}, ".webp": {"WEBP"}, ".png": {"PNG"}}
MEDIA = {".mp4", ".webm", ".gif", ".svg", ".apng", ".avif", ".heic", ".heif", ".jxl", ".tif", ".tiff",
         ".bmp", ".jp2", ".j2k", ".jpf", ".jpx", ".jpe", ".jfif", ".ico"}


def git(*args):
    return subprocess.check_output(["git", *args])


def split_paths(raw):
    return [os.fsdecode(p) for p in raw.split(b"\0") if p]


def jpeg_metadata(image):
    allowed = {("APP0", b"JFIF\0"), ("APP2", b"ICC_PROFILE\0"), ("APP14", b"Adobe")}
    return any(not any(marker == name and payload.startswith(prefix) for name, prefix in allowed)
               for marker, payload in image.applist)


def chunks(data, webp):
    """List RIFF or PNG chunk IDs, including metadata Pillow might not expose."""
    offset = 12 if webp else 8
    while offset + (8 if webp else 12) <= len(data):
        header = data[offset:offset + 8]
        if webp:
            name, size = header[:4], int.from_bytes(header[4:], "little")
            offset += 8 + size + (size % 2)
        else:
            size, name = int.from_bytes(header[:4], "big"), header[4:]
            offset += 12 + size
        if offset > len(data):
            raise ValueError("invalid image chunk")
        yield name
    if offset != len(data):
        raise ValueError("extra bytes in image container")


def inspect(data, suffix):
    with Image.open(BytesIO(data)) as image:
        image.verify()
    with Image.open(BytesIO(data)) as image:
        if image.format not in FORMATS.get(suffix, set()):
            raise ValueError("image type does not match extension")
        exif = image.getexif()
        warnings = set()
        if exif.get(34853):
            warnings.add("GPS")
        if exif or image.info.get("exif"):
            warnings.add("EXIF")
        if any(key.casefold() in {"xmp", "xml:com.adobe.xmp"} for key in image.info):
            warnings.add("XMP")
        if image.info.get("photoshop") or image.info.get("iptc"):
            warnings.add("IPTC/Photoshop")
        if exif.get(274, 1) != 1:
            warnings.add("Orientation")
        if image.format in {"JPEG", "MPO"}:
            if jpeg_metadata(image) or image.info.get("comment") or not data.endswith(b"\xff\xd9"):
                warnings.add("JPEG application metadata")
        elif image.format == "WEBP":
            if set(chunks(data, True)) - {b"VP8 ", b"VP8L", b"VP8X", b"ALPH", b"ICCP", b"ANIM", b"ANMF"}:
                warnings.add("WebP ancillary metadata")
        elif set(chunks(data, False)) - {
            b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"iCCP", b"sRGB", b"gAMA",
            b"cHRM", b"pHYs", b"sBIT", b"bKGD", b"acTL", b"fcTL", b"fdAT",
        }:
            warnings.add("PNG ancillary metadata")
        return warnings, max(image.size) > LIMIT


def system_file(path):
    return any(part in {".DS_Store", "Thumbs.db", "__MACOSX"} or part.startswith("._")
               for part in Path(path).parts)


def evaluate(paths, read, visible, *, audit=False, size_exempt=()):
    counts = Counter()
    rejected = 0
    spellings = {}
    seen_hashes = {}
    collisions = set()
    changed = set(paths)
    for path in visible:
        parts = Path(path).parts
        for size in range(len(Path(GALLERY).parts) + 1, len(parts) + 1):
            spelling = "/".join(parts[:size])
            canonical = unicodedata.normalize("NFC", spelling).casefold()
            names = spellings.setdefault(canonical, {})
            names[spelling] = names.get(spelling, False) or path in changed
            if len(names) > 1 and any(names.values()):
                collisions.add(canonical)
        if Path(path).suffix.lower() in FORMATS:
            digest = sha256(read(path)).digest()
            if digest in seen_hashes and (path in changed or seen_hashes[digest] in changed):
                counts["identical content"] += 1
                # Existing duplicates can be audited without changing either album.
                rejected += 1
            seen_hashes[digest] = path
    if collisions:
        counts["filename or directory collision"] += len(collisions)
        rejected += len(collisions)
    for path in paths:
        suffix = Path(path).suffix.lower()
        if system_file(path):
            counts["system file"] += 1
            rejected += 1
            continue
        if suffix not in FORMATS:
            if suffix in MEDIA and suffix not in {".mp4", ".webm"}:
                counts["image requires manual metadata review"] += 1
                rejected += 1
            continue
        counts["photos"] += 1
        try:
            flags, oversize = inspect(read(path), suffix)
        except (OSError, ValueError, SyntaxError):
            counts["invalid photo"] += 1
            rejected += 1
            continue
        if flags:
            counts["photos with metadata"] += 1
            counts.update(flags)
        if oversize:
            counts["over 2560px"] += 1
        rejected += bool(flags or (oversize and path not in size_exempt))
    print(", ".join(f"{key}: {value}" for key, value in sorted(counts.items())) or "No gallery changes")
    return 0 if audit else int(rejected > 0)


def check_tree(base, head):
    # Exact relocations retain already-published bytes. Copies and edits still get checked.
    paths = split_paths(git("diff", "--find-renames=100%", "--name-only", "--diff-filter=ACMT",
                            "-z", base, head, "--", GALLERY))
    if not paths:
        return 0
    visible = split_paths(git("ls-tree", "-rz", "--name-only", head, "--", GALLERY))
    before = set(split_paths(git("ls-tree", "-rz", "--name-only", base, "--", GALLERY)))
    return evaluate(paths, lambda p: git("show", f"{head}:{p}"), visible, size_exempt=before)


def prepare(args, selected=None):
    tracked = set(split_paths(git("ls-files", "-z", "--", GALLERY)))
    paths = sorted(p for p in split_paths(git("ls-files", "--others", "--exclude-standard", "-z", "--", GALLERY))
                   if Path(p).suffix.lower() in FORMATS and p not in tracked and not system_file(p))
    if selected is not None:
        paths = sorted(set(paths) & set(selected))
    pending = []
    for name in paths:
        path = Path(name)
        flags, oversize = inspect(path.read_bytes(), path.suffix.lower())
        if flags or oversize:
            pending.append((path, flags, oversize))
    print(f"Untracked photos: {len(paths)}. Need metadata removal or resizing: {len(pending)}.")
    if not args.apply:
        return evaluate(paths, lambda p: Path(p).read_bytes(), sorted(tracked | set(paths)), audit=True)
    if pending:
        if not args.backup_dir:
            raise SystemExit("--apply requires a private --backup-dir for original files")
        backup = args.backup_dir.resolve()
        root = Path.cwd()
        if backup == root or root in backup.parents:
            raise SystemExit("Backup must be outside this repository")
        backup.mkdir(mode=0o700, parents=True, exist_ok=False)
        candidates = []
        with TemporaryDirectory(dir=root) as temp:
            for number, (path, flags, oversize) in enumerate(pending):
                original = backup / path
                original.parent.mkdir(parents=True, exist_ok=True)
                copy2(path, original)
                target = Path(temp) / f"{number}{path.suffix}"
                if oversize or "Orientation" in flags:
                    with Image.open(path) as image:
                        if getattr(image, "n_frames", 1) > 1:
                            raise SystemExit("Multi-frame images that need resizing or rotation require manual preparation")
                        resized = ImageOps.exif_transpose(image)
                        resized.thumbnail((LIMIT, LIMIT), Image.Resampling.LANCZOS)
                        options = {"icc_profile": image.info["icc_profile"]} if "icc_profile" in image.info else {}
                        if path.suffix.lower() in {".jpg", ".jpeg"}:
                            resized = resized.convert("RGB") if resized.mode not in {"RGB", "L", "CMYK"} else resized
                            options.update(format="JPEG", quality=88, optimize=True)
                        elif path.suffix.lower() == ".webp":
                            options.update(format="WEBP", quality=88)
                        else:
                            options.update(format="PNG", optimize=True)
                        resized.info.clear()
                        resized.save(target, **options)
                else:
                    copy2(path, target)
                    if not which("exiftool"):
                        raise SystemExit("Install ExifTool to remove metadata without recompressing this photo")
                    subprocess.run(["exiftool", "-overwrite_original", "-all=", "--ICC_Profile:all", str(target)],
                                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                flags, oversize = inspect(target.read_bytes(), path.suffix.lower())
                if flags or oversize:
                    raise SystemExit("Prepared image failed post-write verification; originals are unchanged")
                candidates.append((path, target))
            by_path = {str(path): target for path, target in candidates}
            if evaluate(paths, lambda p: by_path.get(p, Path(p)).read_bytes(), sorted(tracked | set(paths))):
                return 1
            for path, target in candidates:
                target.replace(path)
    return evaluate(paths, lambda p: Path(p).read_bytes(), sorted(tracked | set(paths)))


def import_photos(args):
    source = args.source.resolve()
    root = Path.cwd()
    if not source.is_dir() or source == root or root in source.parents:
        raise SystemExit("Choose a photo directory outside the website repository")
    hook_path = subprocess.run(["git", "config", "--get", "core.hooksPath"], capture_output=True, text=True)
    if hook_path.stdout.strip() != ".githooks" or not os.access(".githooks/pre-push", os.X_OK):
        raise SystemExit("Enable the Gallery pre-push hook with git config --local core.hooksPath .githooks")
    if sys.prefix == sys.base_prefix or not os.getenv("VIRTUAL_ENV"):
        raise SystemExit("Activate the Gallery Python environment before importing")
    events = json.loads(Path("data/gallery.json").read_text())
    normalize = lambda text: unicodedata.normalize("NFC", text).casefold()
    aliases = {}
    for event in events:
        for key in (event.get("media_folder"), event["id"], event.get("catalog_number")):
            if key:
                aliases.setdefault(normalize(key), set()).add(event["media_folder"])
    mapping = {}
    for album in sorted(source.iterdir()):
        if not album.is_dir() or album.is_symlink() or system_file(album.name):
            continue
        photos = [path for path in album.iterdir() if path.is_file() and not path.is_symlink()
                  and not system_file(path.name) and path.suffix.lower() in FORMATS]
        if not photos:
            continue
        match = aliases.get(normalize(album.name), set())
        if len(match) != 1:
            raise SystemExit("An album folder could not be matched unambiguously to a Gallery event")
        for original in photos:
            target = Path(GALLERY) / next(iter(match)) / unicodedata.normalize("NFC", original.name)
            if target in mapping:
                raise SystemExit("Duplicate target filename")
            if target.exists():
                if target.read_bytes() == original.read_bytes():
                    continue
                raise SystemExit("An upload would overwrite an existing photo; no files copied")
            mapping[target] = original
    print(f"Matched {len(mapping)} new photos across {len({p.parent for p in mapping})} events.")
    if not args.apply:
        results = [inspect(p.read_bytes(), p.suffix.lower()) for p in mapping.values()]
        flags = sum(bool(markers) for markers, _ in results)
        sizing = sum(oversize for _, oversize in results)
        print(f"Metadata cleanup needed: {flags}. Resize needed: {sizing}. No files copied.")
        return 0
    copied = []
    completed = False
    try:
        for target, original in mapping.items():
            if not target.parent.is_dir() or target.parent.is_symlink():
                raise SystemExit("The registered event folder is absent or is a symlink")
            with target.open("xb") as output:
                copied.append(target)
                output.write(original.read_bytes())
        status = prepare(args, (str(p) for p in mapping))
        completed = status == 0
        if completed:
            print("Photos are verified and ready to stage. Pages will index them by event folder.")
        return status
    finally:
        if not completed:
            for target in copied:
                target.unlink()



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("audit", help="Read only: report aggregate metadata counts in tracked files")
    prep = sub.add_parser("prepare", help="Dry-run by default; only prepares untracked gallery photos")
    prep.add_argument("--apply", action="store_true")
    prep.add_argument("--backup-dir", type=Path)
    importer = sub.add_parser("import", help="Map external event folders and prepare photos")
    importer.add_argument("source", type=Path)
    importer.add_argument("--apply", action="store_true")
    importer.add_argument("--backup-dir", type=Path)
    check = sub.add_parser("check", help="Validate committed or staged gallery changes")
    check.add_argument("--base")
    check.add_argument("--all", action="store_true", help="Validate metadata for the entire tracked gallery")
    check.add_argument("--head", default="HEAD")
    check.add_argument("--history", action="store_true")
    args = parser.parse_args()
    os.chdir(os.fsdecode(git("rev-parse", "--show-toplevel").strip()))
    if args.command == "audit":
        tracked = split_paths(git("ls-files", "-z", "--", GALLERY))
        return evaluate(tracked, lambda p: Path(p).read_bytes(), tracked, audit=True)
    if args.command == "prepare":
        return prepare(args)
    if args.command == "import":
        return import_photos(args)
    if args.all:
        tracked = split_paths(git("ls-files", "-z", "--", GALLERY))
        return evaluate(tracked, lambda p: Path(p).read_bytes(), tracked, size_exempt=tracked)
    if not args.base:
        paths = split_paths(git("diff", "--cached", "--name-only", "--diff-filter=ACMRT", "-z", "--", GALLERY))
        before = set(split_paths(git("ls-tree", "-rz", "--name-only", "HEAD", "--", GALLERY)))
        return evaluate(paths, lambda p: git("show", f":{p}"), split_paths(git("ls-files", "-z", "--", GALLERY)), size_exempt=before) if paths else 0
    if args.history:
        for sha in git("rev-list", "--reverse", args.head, f"^{args.base}", "--", GALLERY).decode().splitlines():
            if check_tree(sha + "^", sha):
                return 1
    return check_tree(args.base, args.head)


if __name__ == "__main__":
    raise SystemExit(main())
