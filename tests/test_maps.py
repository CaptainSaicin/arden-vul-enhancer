"""Standalone map-link tests. None of these fixtures contains commercial artwork."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pymupdf as fitz

from arden_vul_enhancer import maps


class MapTests(unittest.TestCase):
    def test_dotted_headings_combined_rooms_and_vertical_targets(self):
        toc = [
            [1, "SL4-1. Tunnel to the Upper Halls", 8, {"to": fitz.Point(50, 125)}],
            [1, "AV-3 & AV-4: Hidden chambers", 12, {"to": fitz.Point(50, 90)}],
            [1, "3-40A, 3-40B, 3-40C: Cells", 14, {"to": fitz.Point(50, 77)}],
            [1, "3-101 through 3-103: Combined region", 20, {"to": fitz.Point(50, 50)}],
            [1, "3-40: Main hall", 10, {"to": fitz.Point(50, 36)}],
            [1, "Unkeyed description mentioning SL4-2", 24],
        ]
        d = maps._area_destinations(toc)
        self.assertEqual(d["sl4-1"], (7, 125.0))
        self.assertEqual(d["av-4"], (11, 90.0))
        self.assertEqual(d["3-40a"], (13, 77.0))
        self.assertEqual(d["3-40b"], (13, 77.0))
        self.assertEqual(d["3-40c"], (13, 77.0))
        self.assertEqual(d["3-40"], (9, 36.0))
        self.assertEqual(d["3-103"], (19, 50.0))
        self.assertNotIn("sl4-2", d)

    def test_all_48_map_pages_keep_proportions_and_rectangles_are_clickable(self):
        with tempfile.TemporaryDirectory() as folder:
            maps_file = Path(folder) / "synthetic_maps.pdf"
            with fitz.open() as map_doc:
                for i in range(48):
                    # Every fourth page has a different aspect ratio.
                    w, h = (1200, 900) if i % 4 == 3 else (900, 1200)
                    page = map_doc.new_page(width=w, height=h)
                    page.draw_rect(fitz.Rect(2, 2, w-2, h-2), color=(0.2, 0.2, 0.2))
                map_doc.set_toc([[1, "Synthetic map", 4], [1, "Other map", 48]])
                map_doc.save(maps_file)
            with fitz.open() as document:
                book = document.new_page(width=612, height=792)
                book.insert_text((72, 80), "Synthetic room descriptions")
                book = document.new_page(width=612, height=792)
                book.insert_text((72, 80), "Another room")
                document.set_toc([[1, "AV-1: First room", 1]])
                original_outline = document.get_toc(simple=False)
                xref = original_outline[0][3]["xref"]
                document.xref_set_key(xref, "A", f"<< /S /GoTo /D [{document.page_xref(0)} 0 R /Fit] >>")
                original_action = document.xref_get_key(xref, "A")[1]

                # Placement source uses 6000 x 4500 image-space. Page 4
                # is 1200 x 900 points and will be scaled to 612 x 459.
                placements = {3: [("AV", "1", fitz.Rect(1000, 1000, 1500, 1200))]}
                def sample_image(page):
                    return {"width": 6000, "height": 4500, "bbox": tuple(page.rect)}
                target_toc = [[3, "AV-1: First room", 1, {"to": fitz.Point(72, 120)}]]
                with patch.object(maps, "_read_placements", return_value=placements), \
                     patch.object(maps, "_check_maps", return_value=1.0), \
                     patch.object(maps, "_largest_image", side_effect=sample_image):
                    start, toc, count, linked_pages = maps.append_maps(document, maps_file, target_toc)
                self.assertEqual((start, count, linked_pages), (2, 1, 1))
                self.assertEqual(document.page_count, 50)
                self.assertTrue(all(abs(page.rect.width - 612) < .01 for page in document))
                self.assertAlmostEqual(document[5].rect.height, 459, delta=.02)
                self.assertAlmostEqual(document[2].rect.height, 816, delta=.02)
                links = document[5].get_links()
                self.assertEqual(len(links), 1)
                # PyMuPDF reports the 1-based page number as text when the
                # valid XYZ action has a null X position (it cannot express
                # that action as a regular LINK_GOTO object).
                self.assertEqual(links[0]["page"], "1")
                # The target uses /XYZ null Y null, not an explicit X
                # that would unexpectedly pan the reader to the left.
                link_action = document.xref_get_key(links[0]["xref"], "A")[1]
                self.assertIn("/XYZ null", link_action)
                self.assertIn("null", link_action)
                link_box = fitz.Rect(links[0]["from"])
                self.assertAlmostEqual(link_box.x0, 102, delta=.02)
                self.assertAlmostEqual(link_box.y0, 107.1, delta=.02)
                self.assertTrue(document[5].rect.contains(link_box))

                maps.append_map_bookmarks_preserving_original(document, start, toc)
                flattened = document.get_toc()
                self.assertIn([1, "Maps", 3], flattened)
                self.assertIn([2, "Synthetic map", 6], flattened)
                self.assertIn([2, "Other map", 50], flattened)
                self.assertEqual(document.xref_get_key(xref, "A")[1], original_action)

                saved = Path(folder) / "test_output.pdf"
                document.save(saved)
                with fitz.open(saved) as reopened:
                    self.assertEqual(reopened.page_count, 50)
                    self.assertEqual(len(reopened[5].get_links()), 1)
                    self.assertEqual(len(reopened.get_toc()), 4)

    def test_map_page_count_validation_before_editing(self):
        with tempfile.TemporaryDirectory() as folder:
            short_file = Path(folder) / "short.pdf"
            with fitz.open() as doc:
                for _ in range(2):
                    doc.new_page().insert_text((72, 72), "Not a 48-page map booklet")
                doc.save(short_file)
            with fitz.open() as original:
                original.new_page().insert_text((72, 72), "Unchanged")
                with patch.object(maps, "_read_placements", return_value={}):
                    with self.assertRaisesRegex(ValueError, "48-page"):
                        maps.append_maps(original, short_file, [[1, "AV-1: Test", 1]])
                self.assertEqual(original.page_count, 1)


if __name__ == "__main__":
    unittest.main()
