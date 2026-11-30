"""Images in a claim file: photos, scans, and screenshots.

For each image: size, EXIF date taken, camera, and GPS position, a fingerprint for spotting
near-duplicate photos, and OCR when the image looks like a photo of a document (a receipt, an
invoice, a form). Across the claim file: exact and near-duplicate photos, photos dated before the
date of loss, photos with no date, contact sheets for looking at photos in batches, and a photo
log for captions.

Nothing here judges a photo. A photo dated before the loss, or one with no EXIF data, is a
question to ask, not a finding: messaging apps and screenshots strip EXIF, and camera clocks
are often wrong.

Usage (normally run by run_pipeline.py):
  python3 image_processor.py exif FILE
  python3 image_processor.py sheets --workspace claim-workspace [--per-sheet 12]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claimdocs as cd  # noqa: E402

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".heic", ".heif", ".webp", ".bmp", ".gif")
NEAR_DUPLICATE_BITS = 6      # fingerprints this close (out of 64 bits) look like the same shot
DOCUMENT_WORDS = 25          # OCR text with this many words means the image is probably a document
OCR_IMAGES_AUTO_LIMIT = 40   # in auto mode, OCR images only when the file has this many or fewer
THUMB = (360, 270)


def _image_module():
    PIL = cd._module("PIL")
    if not PIL:
        return None
    from PIL import Image, ImageOps
    try:  # HEIC support when pillow-heif is installed
        import pillow_heif
        pillow_heif.register_heif_opener()
    except Exception:
        pass
    return Image, ImageOps


def _ratio(value):
    try:
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        try:
            return value[0] / value[1]
        except Exception:
            return None


def _dms(values, ref):
    try:
        d, m, s = (_ratio(v) for v in values)
        result = d + m / 60 + s / 3600
        return round(-result if str(ref).upper() in ("S", "W") else result, 6)
    except Exception:
        return None


def read_exif(image):
    exif = image.getexif()
    info = {}
    sub = exif.get_ifd(0x8769) if exif else {}
    taken = sub.get(0x9003) or sub.get(0x9004) or exif.get(0x0132)
    if taken:
        text = str(taken).strip().replace("\x00", "")
        date = text[:10].replace(":", "-")
        info["taken"] = f"{date} {text[11:19]}".strip() if cd.parse_date(date) else text
        info["taken_date"] = cd.parse_date(date)
    make, model = exif.get(0x010F), exif.get(0x0110)
    if make or model:
        info["camera"] = " ".join(str(x).strip().replace("\x00", "") for x in (make, model) if x)
    if exif.get(0x0131):
        info["software"] = str(exif.get(0x0131)).strip()
    gps = exif.get_ifd(0x8825) if exif else {}
    if gps and 2 in gps and 4 in gps:
        lat, lon = _dms(gps[2], gps.get(1, "N")), _dms(gps[4], gps.get(3, "E"))
        if lat is not None and lon is not None:
            info["latitude"], info["longitude"] = lat, lon
    return info


def dhash(image, size=8):
    """64-bit difference hash: survives resizing and recompression, changes with the content."""
    small = image.convert("L").resize((size + 1, size))
    pixels = list(small.tobytes())
    bits = 0
    for row in range(size):
        for col in range(size):
            left, right = pixels[row * (size + 1) + col], pixels[row * (size + 1) + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return f"{bits:016x}"


def hamming(a, b):
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def km_between(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def process_image(ws, rec, path, opts):
    """Claim workspace handler for one image file."""
    modules = _image_module()
    rec["kind"] = "image"
    if not modules:
        rec["status"] = "not_processed"
        rec["warnings"].append("Pillow isn't installed (pip install pillow).")
        return []
    Image, ImageOps = modules
    try:
        with Image.open(path) as original:
            info = read_exif(original)
            image = ImageOps.exif_transpose(original)
            image.load()
    except Exception as exc:
        rec["status"] = "unreadable"
        hint = " For HEIC photos, pip install pillow-heif." if rec["ext"] in (".heic", ".heif") else ""
        rec["warnings"].append(f"Couldn't open the image ({type(exc).__name__}).{hint}")
        return []
    info.update({"width": image.width, "height": image.height, "dhash": dhash(image)})
    rec["image"], rec["pages"] = info, 1
    mode = opts.extra.get("ocr_images", "auto")
    run_ocr = opts.ocr and (mode == "yes" or (mode == "auto" and opts.extra.get("image_count", 0) <= OCR_IMAGES_AUTO_LIMIT))
    text, conf = (cd.ocr_image(image) if run_ocr else (None, None))
    words = len((text or "").split())
    if text and words >= DOCUMENT_WORDS:
        rec["text_path"] = cd.write_page_text(ws, rec["doc_id"], rec["name"], [{"text": text, "method": "ocr", "conf": conf}])
        cd.classify_record(rec, [text], rec["name"])
        if rec["class"] == "unknown":
            rec["class"], rec["needs_review"] = "photo", True
        rec["image"]["document_like"] = True
        rec["sensitive_pages"] = [1] if cd.find_sensitive(text) else []
        if conf is not None and conf < cd.LOW_OCR_CONFIDENCE:
            rec["visual_review_pages"] = [1]
    else:
        rec["class"], rec["class_confidence"], rec["class_source"] = "photo", 0.9, "rules"
    bits = [f"{image.width}x{image.height}"]
    bits.append(f"taken {info['taken']}" if info.get("taken") else "no EXIF date")
    if "latitude" in info:
        bits.append("GPS")
    if rec["image"].get("document_like"):
        bits.append(f"looks like a document ({words} words by OCR)")
    rec["summary"] = "; ".join(bits)
    return []


def analyze_photos(ws, manifest, loss_date=None, per_sheet=12):
    """Near duplicates, photos before the loss, missing dates, GPS spread, contact sheets, photo log."""
    photos = [d for d in manifest["documents"] if d.get("kind") == "image" and d.get("image") and d.get("status") == "ok"]
    findings = {"photos": len(photos), "near_duplicates": [], "before_loss": [], "no_date": [], "sheets": []}
    for i, a in enumerate(photos):
        for b in photos[i + 1:]:
            distance = hamming(a["image"]["dhash"], b["image"]["dhash"])
            if distance <= NEAR_DUPLICATE_BITS:
                findings["near_duplicates"].append([a["doc_id"], b["doc_id"], distance])
                b["image"].setdefault("looks_like", a["doc_id"])
    for photo in photos:
        taken = photo["image"].get("taken_date")
        if not taken and not photo["image"].get("document_like"):
            findings["no_date"].append(photo["doc_id"])
        if loss_date and taken and taken < loss_date:
            photo["image"]["before_loss"] = True
            findings["before_loss"].append([photo["doc_id"], taken])
    located = [(p["image"]["latitude"], p["image"]["longitude"]) for p in photos if "latitude" in p["image"]]
    if len(located) >= 2:
        findings["gps_spread_km"] = round(max(km_between(a, b) for a in located for b in located), 3)
    findings["sheets"] = contact_sheets(ws, photos, per_sheet)
    write_photo_log(ws, photos)
    return findings


def contact_sheets(ws, photos, per_sheet=12):
    modules = _image_module()
    if not modules or not photos:
        return []
    Image, ImageOps = modules
    from PIL import ImageDraw
    cols = 4
    rows = math.ceil(min(per_sheet, len(photos)) / cols)
    sheets = []
    for start in range(0, len(photos), per_sheet):
        batch = photos[start:start + per_sheet]
        rows = math.ceil(len(batch) / cols)
        sheet = Image.new("RGB", (cols * (THUMB[0] + 10) + 10, rows * (THUMB[1] + 40) + 10), "white")
        draw = ImageDraw.Draw(sheet)
        for n, photo in enumerate(batch):
            x, y = 10 + (n % cols) * (THUMB[0] + 10), 10 + (n // cols) * (THUMB[1] + 40)
            try:
                with Image.open(photo["source"]) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    im.thumbnail(THUMB)
                    sheet.paste(im, (x + (THUMB[0] - im.width) // 2, y + (THUMB[1] - im.height) // 2))
            except Exception:
                draw.rectangle([x, y, x + THUMB[0], y + THUMB[1]], outline="red")
            label = f"{photo['doc_id']}  {photo['image'].get('taken', 'no date')}"
            draw.text((x, y + THUMB[1] + 4), label, fill="black")
            draw.text((x, y + THUMB[1] + 18), Path(photo["name"]).name[:48], fill="gray")
            photo["image"]["sheet"] = f"contact-sheets/sheet-{start // per_sheet + 1:02d}.jpg"
        out = ws.sub("contact-sheets") / f"sheet-{start // per_sheet + 1:02d}.jpg"
        sheet.save(out, quality=82)
        sheets.append(ws.rel(out))
    return sheets


def write_photo_log(ws, photos):
    """photo-log.csv: one row per photo. Caption, room, and damage are left for review to fill in."""
    path = ws.root / "photo-log.csv"
    existing = {}
    if path.exists():
        with open(path, newline="", encoding="utf-8") as fh:
            existing = {row["doc_id"]: row for row in csv.DictReader(fh)}
    fields = ["doc_id", "file", "taken", "camera", "latitude", "longitude", "looks_like", "before_loss",
              "sheet", "caption", "room", "damage_shown"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for p in photos:
            info, old = p["image"], existing.get(p["doc_id"], {})
            writer.writerow({"doc_id": p["doc_id"], "file": p["name"], "taken": info.get("taken", ""),
                             "camera": info.get("camera", ""), "latitude": info.get("latitude", ""),
                             "longitude": info.get("longitude", ""), "looks_like": info.get("looks_like", ""),
                             "before_loss": "yes" if info.get("before_loss") else "", "sheet": info.get("sheet", ""),
                             "caption": old.get("caption", ""), "room": old.get("room", ""),
                             "damage_shown": old.get("damage_shown", "")})
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("exif")
    p.add_argument("file")
    p = sub.add_parser("sheets")
    p.add_argument("--workspace", default=cd.DEFAULT_WORKSPACE)
    p.add_argument("--per-sheet", type=int, default=12)
    p.add_argument("--loss-date")
    args = parser.parse_args(argv)
    if args.command == "exif":
        Image, ImageOps = _image_module()
        with Image.open(args.file) as im:
            print(json.dumps({**read_exif(im), "dhash": dhash(im), "size": im.size}, indent=2))
    else:
        ws = cd.Workspace(args.workspace)
        manifest = ws.load()
        loss_date = args.loss_date or (manifest.get("loss_date") or {}).get("date")
        manifest["photo_findings"] = analyze_photos(ws, manifest, loss_date, args.per_sheet)
        ws.save(manifest)
        print(json.dumps(manifest["photo_findings"], indent=2))


if __name__ == "__main__":
    main()
