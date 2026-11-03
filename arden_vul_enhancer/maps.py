"""Append a user's own map booklet and link map area labels into the book.

The rectangle table is adapted from Owen Rodley's avlink (MIT licensed).  The
actual cartography is never packaged with this application; it is loaded only
from the map PDF selected by the user.  Map-page content remains vector/PDF
content and is not rasterized by the enhancer.
"""
from __future__ import annotations

from collections import defaultdict
from importlib import resources
from pathlib import Path
import re

import pymupdf as fitz

from . import data as data_resources

# Original avlink map labels were measured in the map image's pixel space.
# These offsets were applied by avlink in unscaled source-PDF point space.
# Retaining them is important for the keyed labels on dense dungeon maps.
_PAGE_OFFSETS = {
    "AV": (0.0, 10.0), "3": (19.0, 0.0), "4": (5.0, 62.0),
    "SL1": (0.0, 19.0), "SL2": (35.0, 57.0),
    "SL4": (110.0, 0.0), "SL5": (60.0, 60.0),
    "SL6": (22.0, 43.0), "SL7": (37.0, 112.0),
    "SL8": (75.0, 70.0), "SL9": (55.0, 95.0),
    "SL10A": (95.0, 58.0), "SL10B": (185.0, 0.0),
    "SL11": (20.0, 93.0), "SL12": (36.0, 58.0),
    "SL13": (30.0, 108.0), "SL14": (32.0, 166.0),
}

_AREA_CODE = r"(?:SL\d{1,2}[A-Z]?|\d{1,2}|AK|AV|EX|UP|TS)-\d{1,3}[A-Z]?"
# Headings may use a period ("SL4-1. ...") or list several keyed rooms
# ("3-40A, 3-40B, 3-40C: ..."). Match only at the beginning of a title;
# ordinary cross-references elsewhere in the title are not link destinations.
_AREA_TITLE = re.compile(rf"^\s*({_AREA_CODE})(?=[\s:.,;]|$)", re.IGNORECASE)
_AREA_ADDITIONAL = re.compile(rf"^\s*(?:,|&|and)\s*({_AREA_CODE})(?=[\s:.,;]|$)", re.IGNORECASE)
_MAP_LINE = re.compile(
    r"^(?P<index>\d{2})\s+(?P<prefix>[A-Za-z0-9]+)\s+"
    r"(?P<label>[A-Za-z0-9-]+)\s+\((?P<x>\d+),(?P<y>\d+)\)\s+"
    r"(?P<w>\d+)x(?P<h>\d+)\s*$"
)


def _read_placements():
    """Read reference rectangles without depending on the working directory."""
    groups = defaultdict(list)
    try:
        rows = resources.files(data_resources).joinpath("map_links.txt").read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ValueError("The map-link placement data is missing. Extract the entire application download.") from exc
    for line_number, line in enumerate(rows, 1):
        if not line.strip() or line.startswith("#"):
            continue
        match = _MAP_LINE.fullmatch(line)
        if not match:
            raise ValueError(f"The bundled map-link table is damaged at line {line_number}.")
        g = match.groupdict()
        page_index = int(g["index"]) + 2  # avlink's map numbers skip the cover/credits/key
        x, y, w, h = (int(g[k]) for k in ("x", "y", "w", "h"))
        if w < 1 or h < 1 or not (0 <= page_index < 48):
            raise ValueError(f"Invalid map placement at line {line_number}.")
        groups[page_index].append((g["prefix"].upper(), g["label"].upper(), fitz.Rect(x, y, x + w, y + h)))

    # avlink's placement table sometimes contains a duplicate, smaller link box
    # inside a larger box with the same label. Keep the larger, more clickable one.
    for page_index, entries in groups.items():
        removed = set()
        buckets = defaultdict(list)
        for i, (prefix, label, box) in enumerate(entries):
            buckets[(prefix, label)].append((i, box))
        for bucket in buckets.values():
            for i, rect_i in bucket:
                for j, rect_j in bucket:
                    if i != j and rect_i.intersects(rect_j) and rect_i.get_area() < rect_j.get_area():
                        removed.add(i)
        groups[page_index] = [item for i, item in enumerate(entries) if i not in removed]
    return dict(groups)


def _area_destinations(toc):
    """Destination map from the enhancer's accurate, reviewed area bookmarks."""
    destinations = {}
    for entry in toc:
        # The enhancer's 4-column TOC stores zero-based destinations in entry[3].
        level, title, pdf_page = entry[:3]
        match = _AREA_TITLE.match(title)
        if not match:
            continue
        target = pdf_page - 1
        if target < 0:
            continue
        detail = entry[3] if len(entry) > 3 and isinstance(entry[3], dict) else {}
        to = detail.get("to")
        y = float(to.y) if isinstance(to, fitz.Point) else float(to[1]) if isinstance(to, (list, tuple)) else 35.0
        position = (target, y)
        destinations.setdefault(match.group(1).lower(), position)
        # Some reviewed headings identify multiple locations under one
        # description. Give each explicitly named location the same target.
        remainder = title[match.end():]
        while additional := _AREA_ADDITIONAL.match(remainder):
            destinations.setdefault(additional.group(1).lower(), position)
            remainder = remainder[additional.end():]

    # The keyed text/ToC occasionally names a combined room, or has only letter
    # subdivisions. Use the first keyed room in those cases, never a guess based
    # on another map's physical coordinates.
    for name, (page, y) in list(destinations.items()):
        match = re.fullmatch(r"(.+-\d+)[a-z]", name)
        if match:
            destinations.setdefault(match.group(1), (page, y))
    # The Complete volume also has the range heading "3-101 through
    # 3-103". Both secondary labels share that keyed description.
    for alias, original in {"3-102": "3-101", "3-103": "3-101"}.items():
        if original in destinations:
            destinations.setdefault(alias, destinations[original])
    return destinations


def _target_for(name, destinations):
    target = destinations.get(name)
    if target is not None:
        return target
    # Some keyed labels on the maps refer to rooms not explicitly bookmarked.
    # Prefer their immediate parent, otherwise leave the map label unlinked.
    match = re.fullmatch(r"(.+-\d+)[a-z]", name)
    if match:
        return destinations.get(match.group(1))
    return None


def _largest_image(page):
    infos = page.get_image_info()
    return max(infos, key=lambda item: fitz.Rect(item["bbox"]).get_area()) if infos else None


def _check_maps(maps):
    if len(maps) != 48:
        raise ValueError("Choose the original 48-page blue or black Maps of Arden Vul PDF.")
    if maps.needs_pass or maps.is_encrypted:
        raise ValueError("The selected maps PDF is locked. Choose an unlocked copy you can use.")
    # Verify the reference images used for positioning the hand-reviewed boxes.
    # A different maps printing/layout must not receive confidently wrong boxes.
    probe = _largest_image(maps[3])
    if probe is None:
        raise ValueError("The selected maps PDF is missing its world-map image.")
    width, height = probe["width"], probe["height"]
    if width < 1000 or abs(height / width - 5565 / 6000) > .005:
        raise ValueError("The selected maps PDF has an unsupported map layout.")
    image_scale = 6000.0 / width
    # All keyed maps must use the same layout as avlink's placement table.
    probes = {6: (6428, 8000), 15: (5403, 10000), 38: (8000, 6131)}
    for index, (expected_w, expected_h) in probes.items():
        image = _largest_image(maps[index])
        if image is None:
            raise ValueError(f"The selected map PDF is missing artwork on page {index + 1}.")
        actual_w = image["width"] * image_scale
        actual_h = image["height"] * image_scale
        width_tolerance = 50 if index == 15 else max(10, expected_w * .01)
        if abs(actual_w - expected_w) > width_tolerance or abs(actual_h - expected_h) > expected_h * .01:
            raise ValueError(f"The map on page {index + 1} does not match the supported layout.")
    return image_scale


def _fix_vertical_only_action(doc, link_xref, page_number, y):
    """GoTo XYZ with null X/zoom: jump vertically without panning sideways.

    PyMuPDF's high-level internal links encode an explicit X=0. PDF's /XYZ
    destination supports null coordinates to retain the reader's current X
    scroll and zoom, so we replace just the newly created map-link action.
    """
    page = doc[page_number]
    y = max(0.0, min(page.rect.height, y))
    pdf_y = page.rect.height - y  # source pages are unrotated in this edition
    doc.xref_set_key(
        link_xref, "A",
        f"<< /S /GoTo /D [{doc.page_xref(page_number)} 0 R /XYZ null {pdf_y:.3f} null] >>",
    )


def _clean_title(title):
    return " ".join(title.replace("\r", " ").replace("\n", " ").split())


def append_maps(doc, maps_path, destination_toc, *, notify=None, check_cancel=None):
    """Append all 48 pages and add visible, clickable boxes where avlink has data.

    Returns (map_start_page_index, map_bookmarks, link_count, annotated_pages).
    The caller owns the destination doc and its final ToC / page-label update.
    """
    path = Path(maps_path).expanduser().resolve()
    if not path.is_file() or path.suffix.lower() != ".pdf":
        raise ValueError("Choose an existing blue or black Arden Vul maps PDF.")
    placements = _read_placements()
    destinations = _area_destinations(destination_toc)
    if not destinations:
        raise ValueError("No keyed room destinations were available for the map links.")
    map_start = doc.page_count
    link_count = 0
    linked_pages = 0
    with fitz.open(path) as maps:
        image_scale = _check_maps(maps)
        # On the supplied PDFs these match at 6000 px on the calibration map.
        # avlink's older black PDF has half-sized image pixels, in which case
        # reference rects must be divided by twice the stored pixel dimensions.
        is_blue_layout = _largest_image(maps[15])["width"] * image_scale < 5380
        map_toc = [(int(level), _clean_title(title), int(page)) for level, title, page in maps.get_toc()]
        for source_index, source in enumerate(maps):
            if check_cancel:
                check_cancel()
            if source.rotation:
                raise ValueError("Rotated map pages are not supported by this map placement table.")
            # Width is *exactly* the book width, height follows the map ratio.
            width = doc[0].rect.width
            scale = width / source.rect.width
            height = source.rect.height * scale
            dest_page = doc.new_page(width=width, height=height)
            dest_page.show_pdf_page(dest_page.rect, maps, source_index, keep_proportion=True)

            entries = placements.get(source_index, ())
            image = _largest_image(source) if entries else None
            if image:
                image_bbox = fitz.Rect(image["bbox"])
                iw, ih = image["width"] * image_scale, image["height"] * image_scale
                prefix = entries[0][0]
                dx, dy = _PAGE_OFFSETS.get(prefix, (0., 0.))
                if source_index == 28:  # second map for Sub-Level 6
                    dx, dy = 15., 0.
                if prefix == "4" and is_blue_layout:
                    dx, dy = 0., 62.
                drawn = []
                for entry_prefix, label, source_box in entries:
                    area = label if "-" in label else f"{entry_prefix}-{label}"
                    target = _target_for(area.lower(), destinations)
                    if target is None:
                        continue
                    x0 = image_bbox.x0 + source_box.x0 / iw * image_bbox.width + dx
                    y0 = image_bbox.y0 + source_box.y0 / ih * image_bbox.height + dy
                    x1 = image_bbox.x0 + source_box.x1 / iw * image_bbox.width + dx
                    y1 = image_bbox.y0 + source_box.y1 / ih * image_bbox.height + dy
                    box = fitz.Rect(x0 * scale, y0 * scale, x1 * scale, y1 * scale)
                    if not box.is_valid or box.is_empty or not dest_page.rect.contains(box):
                        continue
                    target_page, target_y = target
                    # We need the new annotation's xref to encode a vertical-only
                    # PDF destination, without shifting the reading window left.
                    next_xref = doc.xref_length()
                    dest_page.insert_link({"kind": fitz.LINK_GOTO, "from": box,
                                           "page": target_page, "to": fitz.Point(0, target_y), "zoom": 0})
                    if doc.xref_length() != next_xref + 1:
                        raise ValueError("Could not create a reliable clickable map rectangle.")
                    _fix_vertical_only_action(doc, next_xref, target_page, target_y)
                    drawn.append(box)
                    link_count += 1
                if drawn:
                    linked_pages += 1
                    # One graphics stream per page (rather than thousands of tiny
                    # page objects). Translucent amber makes boxes visible on
                    # both the light-blue and black cartography.
                    shape = dest_page.new_shape()
                    for rect in drawn:
                        shape.draw_rect(rect)
                    shape.finish(color=(.93, .63, .13), fill=(1., .88, .46),
                                 width=.65, fill_opacity=.10, stroke_opacity=.95)
                    shape.commit(overlay=True)
            if notify:
                notify(source_index + 1, len(maps))
    # Source map ToC is one-based, and retains its own hierarchy. The caller
    # appends this hierarchy beneath a single 'Maps' parent bookmark.
    bookmarks = [(level, title, map_start + page) for level, title, page in map_toc]
    return map_start, bookmarks, link_count, linked_pages


def _append_outline_node(doc, parent_xref, title, page_num, previous=None):
    """Append an outline child without rewriting pre-existing bookmark actions."""
    xref = doc.get_new_xref()
    doc.update_object(xref, "<< >>")
    doc.xref_set_key(xref, "Title", fitz.get_pdf_str(title))
    doc.xref_set_key(xref, "Parent", f"{parent_xref} 0 R")
    doc.xref_set_key(xref, "Dest", f"[{doc.page_xref(page_num - 1)} 0 R /Fit]")
    if previous is None:
        doc.xref_set_key(parent_xref, "First", f"{xref} 0 R")
    else:
        doc.xref_set_key(previous, "Next", f"{xref} 0 R")
        doc.xref_set_key(xref, "Prev", f"{previous} 0 R")
    doc.xref_set_key(parent_xref, "Last", f"{xref} 0 R")
    return xref


def append_map_bookmarks_preserving_original(doc, map_start, map_bookmarks):
    """Add a Maps root and its sub-bookmarks while preserving original /Fit actions.

    doc.set_toc() rewrites the user's own source outline actions. Instead add
    only new outline objects when the navigation patch was not selected.
    """
    root_kind, root_reference = doc.xref_get_key(doc.pdf_catalog(), "Outlines")
    root_already_existed = root_kind == "xref"
    if root_kind != "xref":
        doc.set_toc([[1, "Maps", map_start + 1]])
        root_kind, root_reference = doc.xref_get_key(doc.pdf_catalog(), "Outlines")
        root = int(root_reference.split()[0])
        _, maps_ref = doc.xref_get_key(root, "First")
        maps_node = int(maps_ref.split()[0])
    else:
        root = int(root_reference.split()[0])
        last_kind, last_ref = doc.xref_get_key(root, "Last")
        previous = int(last_ref.split()[0]) if last_kind == "xref" else None
        maps_node = _append_outline_node(doc, root, "Maps", map_start + 1, previous)
    stack = [(0, maps_node)]
    last_child = {}
    counts = defaultdict(int)
    for level, title, pdf_page in map_bookmarks:
        while len(stack) > 1 and stack[-1][0] >= level:
            stack.pop()
        parent = stack[-1][1]
        node = _append_outline_node(doc, parent, title, pdf_page, last_child.get(parent))
        last_child[parent] = node
        # Record total descendants for each ancestor, for expanded/collapsed UI.
        for _, ancestor in stack:
            counts[ancestor] += 1
        stack.append((level, node))
    for node, count in counts.items():
        if count:
            # Keep the whole Maps group collapsed by default; its subheads
            # expand when the user opens it in the PDF reader.
            doc.xref_set_key(node, "Count", str(-count if node == maps_node else count))
    ckind, cvalue = doc.xref_get_key(root, "Count")
    count = int(cvalue) if ckind == "int" else 0
    if root_already_existed:
        doc.xref_set_key(root, "Count", str(count + 1 if count >= 0 else count - 1))
