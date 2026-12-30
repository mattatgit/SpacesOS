import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from presets import DEFAULTS, request, validate


class TestPresets(unittest.TestCase):
    def test_schema(self):
        for key, value in [
            ("radius", None),
            ("radius", 100),
            ("first", "#fff"),
            ("edge", -1),
            ("dx", float("nan")),
            ("gradient", 1),
            ("tint", "url(file)"),
            ("opacity", True),
        ]:
            data = copy.deepcopy(DEFAULTS)
            data["roles"]["dock.live"][key] = value
            with self.assertRaises(ValueError):
                validate(data)
        for key, value in [
            ("version", 2),
            ("version", True),
            ("messages", []),
            ("effect", {}),
            ("roles", {}),
        ]:
            with self.assertRaises(ValueError):
                validate(DEFAULTS | {key: value})
        for strength in [0, 16, 1.5, True]:
            with self.assertRaises(ValueError):
                validate(
                    DEFAULTS | {"effect": {"strength": strength, "saturation": 114}}
                )

    def test_failed_read_does_not_redirect_save(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            current = request(root, dict(op="save", name="A", data=DEFAULTS))
            broken = root / "presets/B.json"
            broken.write_bytes(b"{")
            draft = copy.deepcopy(current["data"])
            draft["roles"]["dock.live"]["opacity"] = 40
            with self.assertRaises(ValueError):
                request(root, dict(op="load", name="B"))
            request(root, dict(op="save", name=current["name"], data=draft))
            self.assertEqual(request(root, dict(op="load", name="A"))["data"], draft)
            self.assertEqual(broken.read_bytes(), b"{")

    def test_legacy_collection_is_read_without_rewriting(self):
        old = copy.deepcopy(DEFAULTS)
        for key in ("quick.dark", "quick.light"):
            del old["roles"][key]
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "presets/Original.json"
            path.parent.mkdir()
            path.write_text(json.dumps(old))
            self.assertEqual(
                request(Path(tmp), dict(op="load", name="Original"))["data"], DEFAULTS
            )
            self.assertEqual(json.loads(path.read_text()), old)
            del old["roles"]["bar.dark"]
            path.write_text(json.dumps(old))
            with self.assertRaises(ValueError):
                request(Path(tmp), dict(op="load", name="Original"))

    def test_explicit_round_trip(self):
        example = json.loads(Path(__file__).with_name("Graphite.json").read_text())
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertFalse(request(root, dict(op="init"))["names"])
            self.assertFalse(list(root.iterdir()))
            for name in ("../test", "", "test/doc", "~", "a" * 41):
                with self.assertRaises(ValueError):
                    request(root, dict(op="save", data=example, name=name))
            request(root, dict(op="save", name="Graphite", data=example))
            self.assertEqual(
                request(root, dict(op="load", name="Graphite"))["data"], example
            )
            with self.assertRaises(ValueError):
                request(
                    root, dict(op="save", name="Graphite", data=example | {"draft": ""})
                )
            request(root, dict(op="export", name="Review", data=example))
            self.assertEqual(
                (root / "presets/Graphite.json").read_bytes(),
                (root / "exports/Review.json").read_bytes(),
            )
            (root / "presets/Link.json").symlink_to(root / "presets/Graphite.json")
            with self.assertRaises(ValueError):
                request(root, dict(op="load", name="Link"))
            self.assertEqual(request(root, dict(op="init"))["names"], ["Graphite"])


if __name__ == "__main__":
    unittest.main()
