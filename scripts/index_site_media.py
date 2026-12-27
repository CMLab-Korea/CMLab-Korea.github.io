#!/usr/bin/env python3
"""Create upload folders and index site media from the editable catalogs."""
import argparse
from datetime import date
from filecmp import cmp
import json
from pathlib import Path
import re
from shutil import copyfile
import subprocess
from tempfile import TemporaryDirectory
from unicodedata import normalize
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
IMAGE_EXTENSIONS = {".webp", ".png", ".jpg", ".jpeg", ".gif", ".avif"}
VIDEO_EXTENSIONS = {".mp4", ".webm"}
CONVERTED_VIDEO_EXTENSIONS = {".mov", ".m4v", ".mkv", ".avi", ".mpg", ".mpeg", ".ogv", ".wmv"}
PAPERS = Path("assets/media/publications")
PAPER_PREVIEWS = Path("assets/media/publication-previews")
GALLERY = Path("assets/img/gallery")
GALLERY_PREVIEWS = Path("assets/media/gallery-previews")
GALLERY_NATIVE_IMAGES = IMAGE_EXTENSIONS | {".svg", ".apng", ".ico", ".jfif", ".jpe"}
GALLERY_CONVERTED_IMAGES = {".heic", ".heif", ".tif", ".tiff", ".bmp", ".jxl", ".jp2"}
FOLDER_LIMIT = 180
RETIRED_SITE = re.compile(r"(?<![\w-])cmlab\.cau\.ac\.kr(?=$|[./:#?\s\"'])", re.I)
SITES_IMAGE = re.compile(r"\.googleusercontent\.com/sitesv-images-rt/", re.I)
EDITORIAL_SOURCE_FIELDS = {"source_url", "source_site", "distinction_source", "source_links",
                           "source_media", "source_images"}


def filename_order(path):
    chunks = re.split(r"(\d+)", path.name.casefold())
    return tuple(int(chunk) if n % 2 else chunk for n, chunk in enumerate(chunks))


def assets(directory, extensions, stem=None):
    if not directory.is_dir():
        return []
    files = (
        path for path in directory.iterdir()
        if path.is_file()
        and path.suffix.lower() in extensions
        and (stem is None or path.stem.casefold() == stem)
    )
    return [path.relative_to(ROOT).as_posix()
            for path in sorted(files, key=lambda path: (filename_order(path), path.name))]


def load(file):
    return json.loads(file.read_text(encoding="utf-8"))


def save(file, records):
    file.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def shorten(name, limit=FOLDER_LIMIT):
    return name.encode("utf-8")[:limit].decode("utf-8", errors="ignore").rstrip(" .")


def title_folder(title):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " - ", normalize("NFC", title))
    name = shorten(" ".join(name.split()).strip(" .-"))
    if re.fullmatch(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", name, re.I):
        name = "_" + name
    return name or "Untitled"


def animated_gif(path):
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-read_intervals", "%+#2", "-show_entries", "frame=pts", "-of", "json", str(path),
    ], check=True, capture_output=True, text=True)
    return len(json.loads(probe.stdout).get("frames", [])) > 1


def browser_mp4(path):
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,pix_fmt", "-of", "json", str(path),
    ], check=True, capture_output=True, text=True)
    streams = json.loads(probe.stdout).get("streams", [])
    return bool(streams and streams[0].get("codec_name") == "h264"
                and streams[0].get("pix_fmt") in ("yuv420p", "yuvj420p"))


def stage_publication_preview(paper):
    image, video = paper["teaser"], paper["teaser_video"]
    local_gif = image.startswith(f"{PAPERS.as_posix()}/") and image.lower().endswith(".gif")
    source = None
    if video.startswith(f"{PAPERS.as_posix()}/"):
        extension = Path(video).suffix.lower()
        if (extension in CONVERTED_VIDEO_EXTENSIONS or extension == ".gif"
                or (extension == ".mp4" and not browser_mp4(ROOT / video))):
            source = video
    elif not video and local_gif and animated_gif(ROOT / image):
        source = image

    poster = video if not image and video.startswith(f"{PAPERS.as_posix()}/") else None
    if local_gif and (source or video):
        poster = image
    if not (source or poster):
        return

    output = PAPER_PREVIEWS / str(paper["id"])
    (ROOT / output.parent).mkdir(parents=True, exist_ok=True)
    ffmpeg = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
    scale = "scale=w='min(iw,1280)':h='min(ih,1280)':force_original_aspect_ratio=decrease:force_divisible_by=2"
    if source:
        mp4 = output.with_suffix(".mp4")
        subprocess.run([
            *ffmpeg, "-i", str(ROOT / source), "-map", "0:v:0", "-map", "0:a:0?", "-vf", scale,
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "23",
            "-c:a", "aac", "-movflags", "+faststart", str(ROOT / mp4),
        ], check=True)
        paper["teaser_video"] = mp4.as_posix()
    if poster:
        still = output.with_suffix(".jpg")
        subprocess.run([
            *ffmpeg, "-i", str(ROOT / poster), "-map", "0:v:0", "-frames:v", "1",
            "-vf", scale, "-q:v", "3", "-update", "1", str(ROOT / still),
        ], check=True)
        paper["teaser"] = still.as_posix()


def resolve_publication_media(paper, root=ROOT, aliases=None):
    """Resolve source media without writing the catalog or generating previews."""
    aliases = aliases or {}
    from sync_publications import validate_folder
    folder = PAPERS / validate_folder(paper["media_folder"])
    label = f'{paper["catalog_number"]} ({paper["id"]})'
    media = {}
    files = sorted((root / folder).glob("*"), key=lambda path: (filename_order(path), path.name))
    for field, extensions, preferred in (
        ("teaser", IMAGE_EXTENSIONS, "teaser"),
        ("teaser_video", VIDEO_EXTENSIONS | CONVERTED_VIDEO_EXTENSIONS, "preview"),
    ):
        reference = paper.get(field) or ""
        local = ""
        external = ""
        if reference:
            url = urlsplit(reference)
            if url.scheme:
                if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
                    raise ValueError(f"{label}: unsafe {field} URL: {reference!r}")
                external = reference
            else:
                path = Path(reference)
                if (not path.is_relative_to("assets") or ".." in path.parts or path.as_posix() != reference
                        or any(c in reference for c in ("\\", "\x00"))):
                    raise ValueError(f"{label}: unsafe {field} path: {reference!r}")
                if path.is_relative_to(PAPER_PREVIEWS):
                    if path.parent != PAPER_PREVIEWS or path.stem != str(paper["id"]):
                        raise ValueError(f"{label}: {field} points to another publication's preview")
                else:
                    target = Path(aliases.get(reference, reference))
                    if target.is_relative_to(PAPERS) and target.parent != folder:
                        raise ValueError(f"{label}: {field} points outside its assigned folder: {reference!r}")
                    if target.suffix.lower() not in extensions:
                        raise ValueError(f"{label}: unsupported {field} file: {reference!r}")
                    if (root / target).is_file():
                        local = target.as_posix()
                    elif target.parent != folder:
                        raise ValueError(f"{label}: missing {field} outside its assigned folder: {reference!r}")

        matches = [p.relative_to(root).as_posix() for p in files
                   if p.suffix.lower() in extensions and p.is_file()
                   and not p.name.startswith(".") and p.relative_to(root).as_posix() not in aliases]
        preferred_matches = [p for p in matches if Path(p).stem.casefold() == preferred]
        choices = preferred_matches or matches
        if external:
            media[field] = external
        elif local and (not preferred_matches or local in preferred_matches):
            media[field] = local
        elif len(choices) <= 1:
            media[field] = choices[0] if choices else ""
        else:
            names = ", ".join(Path(p).name for p in choices)
            raise ValueError(f"{label}: ambiguous {field} in {folder}: {names}. "
                             f"Keep one {preferred} file or set an explicit selection.")
        selected = media[field]
        if selected and not external:
            path = root / selected
            if not path.resolve().is_relative_to(root.resolve()) or not path.stat().st_size:
                raise ValueError(f"{label}: unsafe or empty {field}: {selected}")
    return media


def check_source_media(paper):
    """Check selected local bytes before the existing browser preview conversion."""
    from PIL import Image
    image, video = paper["teaser"], paper["teaser_video"]
    try:
        if image.startswith("assets/"):
            with Image.open(ROOT / image) as source:
                source.verify()
        if video.startswith("assets/"):
            probe = subprocess.run([
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height:format=format_name", "-of", "json", str(ROOT / video),
            ], check=True, capture_output=True, text=True)
            details = json.loads(probe.stdout)
            streams = details.get("streams", [])
            formats = set(details.get("format", {}).get("format_name", "").split(","))
            containers = {"mov", "mp4", "m4v", "matroska", "webm", "avi", "mpeg",
                          "mpegvideo", "mpegts", "ogg", "asf"}
            if (not formats & containers or not streams or not streams[0].get("width")
                    or not streams[0].get("height") or probe.stderr):
                raise ValueError("file has no readable video stream")
    except (OSError, ValueError, SyntaxError, subprocess.CalledProcessError) as error:
        raise ValueError(f'{paper["catalog_number"]}: invalid publication media '
                         f'(image={image!r}, video={video!r}): {error}') from error


def index_publication_media(stage_previews=False):
    paper_file = ROOT / "data/publications.json"
    manifest = ROOT / "data/media-migration.json"
    aliases = load(manifest).get("legacy_paths", {}) if manifest.is_file() else {}
    papers = load(paper_file)
    for paper in papers:
        paper.update(resolve_publication_media(paper, ROOT, aliases))
        if stage_previews:
            check_source_media(paper)
            folder = ROOT / PAPERS / paper["media_folder"]
            # A preferred animated preview GIF can supply video without displacing the chosen poster.
            if not paper["teaser_video"]:
                gifs = [p for p in assets(folder, {".gif"}, "preview") if p not in aliases]
                if len(gifs) > 1:
                    raise ValueError(f'{paper["catalog_number"]}: ambiguous preview GIFs in {folder}')
                if gifs:
                    gif = ROOT / gifs[0]
                    if not gif.resolve().is_relative_to(ROOT.resolve()):
                        raise ValueError(f'{paper["catalog_number"]}: unsafe preview GIF: {gifs[0]}')
                    if animated_gif(gif):
                        paper["teaser_video"] = gifs[0]
            stage_publication_preview(paper)
    save(paper_file, papers)


def gallery_preview(path, event_id, index):
    source = ROOT / path
    relative = GALLERY_PREVIEWS / event_id / f"{index}.jpg"
    target = ROOT / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.suffix.lower() in {".heic", ".heif"}:
        with TemporaryDirectory() as scratch:
            directory = Path(scratch)
            subprocess.run(["heif-convert", "-q", "88", str(source), str(directory / "image.jpg")], check=True)
            first = min(directory.glob("*.jpg"), key=filename_order)
            copyfile(first, target)
    else:
        subprocess.run([
            "ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(source),
            "-frames:v", "1", "-vf", "scale='min(1600,iw)':-1", "-q:v", "3",
            "-update", "1", str(target),
        ], check=True)
    return relative.as_posix()


def validate_gallery(events, root):
    fields = ("id", "catalog_number", "title", "title_ko", "summary", "summary_ko",
              "date", "location", "category", "media_folder")
    categories = {"Conference", "Seminar", "Lab gathering", "Milestone", "Outreach"}
    for event in events:
        for field in fields:
            if not isinstance(event.get(field), str) or not event[field].strip():
                raise ValueError(f'Gallery {event.get("id", "?")}: missing {field}')
        if event["category"] not in categories or not re.fullmatch(r"L[1-9][0-9]*", event["catalog_number"]):
            raise ValueError(f'Gallery {event["id"]}: invalid category or catalog number')
        start_label, end_label = event["date"], event.get("end_date", event["date"])
        bounds = []
        for label in (start_label, end_label):
            if not re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?", label):
                raise ValueError(f'Gallery {event["id"]}: invalid date precision')
            bounds.append(date.fromisoformat(label + "-01" if len(label) == 7 else label))
        if bounds[1] < bounds[0]:
            raise ValueError(f'Gallery {event["id"]}: invalid date range')
        folder = GALLERY / event["media_folder"]
        media = event.get("media", [])
        if not isinstance(media, list) or any(not isinstance(path, str) for path in media) or len(set(media)) != len(media):
            raise ValueError(f'Gallery {event["id"]}: invalid or duplicate media')
        for name in media:
            path = Path(name)
            if path.parent != folder or not (root / path).is_file():
                raise ValueError(f'Gallery {event["id"]}: invalid media reference {name!r}')
    for field in ("id", "catalog_number"):
        if len({event[field] for event in events}) != len(events):
            raise ValueError(f"Duplicate Gallery {field}")


def index_gallery_media(stage_previews=False):
    gallery_file = ROOT / "data/gallery.json"
    events = sorted(load(gallery_file), key=lambda event: event["date"], reverse=True)
    if stage_previews:
        validate_gallery(events, ROOT)
    assigned = [event["catalog_number"] for event in events if event.get("catalog_number")]
    if len(set(assigned)) != len(assigned) or any(not re.fullmatch(r"L[1-9][0-9]*", n) for n in assigned):
        raise ValueError("Invalid or duplicate Gallery catalog number")
    next_number = max((int(n[1:]) for n in assigned), default=0) + 1
    folders = set()
    for event in events:
        folder = event.get("media_folder") or event["id"]
        if not folder or title_folder(folder) != folder or folder in folders:
            raise ValueError(f"Invalid or duplicate Gallery media folder {folder!r}")
        folders.add(folder)
        event["media_folder"] = folder
        if not event.get("catalog_number"):
            event["catalog_number"] = f"L{next_number}"
            next_number += 1
    for event in events:
        folder = ROOT / GALLERY / event["media_folder"]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / ".gitkeep").touch(exist_ok=True)
        media = assets(folder, GALLERY_NATIVE_IMAGES | GALLERY_CONVERTED_IMAGES | VIDEO_EXTENSIONS)
        if stage_previews:
            media = [gallery_preview(path, event["id"], index)
                     if Path(path).suffix.lower() in GALLERY_CONVERTED_IMAGES else path
                     for index, path in enumerate(media, 1)]
        event["media"] = media
        event.pop("images", None)
    save(gallery_file, events)


def index_profile_photos():
    people_file = ROOT / "data/people.json"
    people = load(people_file)
    for person in people:
        if person.get("photo_upload"):
            target = ROOT / person["photo_upload"]
            matches = assets(target.parent, IMAGE_EXTENSIONS, target.name)
            if len(matches) > 1:
                raise ValueError(f"Choose one portrait file for {person['name']}")
            if matches:
                person["photo"] = matches[0]
    save(people_file, people)


def check_publication_alias_removals(site, base):
    removed = subprocess.check_output([
        "git", "diff", "--no-renames", "--diff-filter=D", "--name-only", "-z",
        base, "HEAD", "--", PAPERS.as_posix(),
    ]).decode().split("\0")
    aliases = load(site / "data/media-migration.json").get("legacy_paths", {})
    removed = set(removed)
    for old, current in aliases.items():
        if current in removed and not (site / current).is_file() and not (site / old).is_file():
            raise ValueError(f"Historical media URL would disappear: {old} (source {current}). "
                             "Restore the source or obtain approval for a compatibility mapping update.")


def copy_legacy_media_paths():
    aliases = load(ROOT / "data/media-migration.json").get("legacy_paths", {})
    for old, current in aliases.items():
        original = ROOT / current
        alias = ROOT / old
        if not original.is_file():
            continue
        if alias.exists():
            if not alias.is_file() or not cmp(original, alias, shallow=False):
                raise ValueError(f"Historical media URL conflicts with a staged file: {old}")
            continue
        alias.parent.mkdir(parents=True, exist_ok=True)
        copyfile(original, alias)


def omit_retired_site_sources(value):
    """Omit old site references from editorial fields in the staged catalog only."""
    if isinstance(value, list):
        return [omit_retired_site_sources(item) for item in value]
    if not isinstance(value, dict):
        return value

    def retired_source(item):
        text = json.dumps(item, ensure_ascii=False)
        return RETIRED_SITE.search(text) or SITES_IMAGE.search(text)

    result = {}
    for field, item in value.items():
        if field in EDITORIAL_SOURCE_FIELDS:
            if isinstance(item, list):
                item = [source for source in item if not retired_source(source)]
            elif retired_source(item):
                continue
        result[field] = omit_retired_site_sources(item)
    return result


def check_staged_site_links():
    """Clean editorial references and catch active links to the retired site."""
    for path in (ROOT / "data").glob("*.json"):
        record = load(path)
        public_record = omit_retired_site_sources(record)
        if public_record != record:
            save(path, public_record)

    check_active_site_links(ROOT)


def check_active_site_links(site):
    text_suffixes = {".html", ".js", ".css", ".json", ".svg", ".xml", ".txt"}
    for path in site.rglob("*"):
        if path.is_file() and path.suffix.lower() in text_suffixes:
            source = path.read_text(encoding="utf-8")
            if RETIRED_SITE.search(source) or SITES_IMAGE.search(source):
                raise ValueError(f"Retired CMLab site reference in {path.relative_to(site)}")
            if "cmlab-web-assets/data/publication-stats.js" in source:
                raise ValueError(f"Derived publication statistics feed in {path.relative_to(site)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--publications-only", action="store_true")
    scope.add_argument("--gallery-only", action="store_true")
    scope.add_argument("--for-deploy", action="store_true")
    scope.add_argument("--sync-folders", action="store_true", help="Create and register upload folders")
    parser.add_argument("--site-dir", type=Path, help="Index a staged deployment directory")
    parser.add_argument("--media-base", help="Compare historical publication URLs with this Git commit")
    options = parser.parse_args()
    if options.site_dir:
        if not options.for_deploy:
            parser.error("--site-dir requires --for-deploy")
        ROOT = options.site_dir.resolve()
    if not options.gallery_only:
        from sync_publications import sync
        sync(ROOT)
        index_publication_media(stage_previews=bool(options.site_dir))
    if not options.publications_only:
        index_gallery_media(stage_previews=bool(options.site_dir))
    if not (options.publications_only or options.sync_folders or options.gallery_only):
        index_profile_photos()
    if options.site_dir:
        from validate_journal_metrics import validate_public_projection
        if options.media_base:
            check_publication_alias_removals(ROOT, options.media_base)
        copy_legacy_media_paths()
        check_staged_site_links()
        validate_public_projection(load(ROOT / "data/journals.json"))
