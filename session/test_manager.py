"""Offline desktop-entry and folder tests. No host files or applications."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

BASE = Path(__file__).parent


class ManagerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.entries = self.home / ".local/share/applications"
        self.entries.mkdir(parents=True)
        self.env = {
            "PATH": os.environ["PATH"],
            "GI_TYPELIB_PATH": os.environ.get("GI_TYPELIB_PATH", ""),
            "SPACES_CURSOR_PATH": os.environ["SPACES_CURSOR_PATH"],
            "HOME": tmp.name,
            "XDG_CURRENT_DESKTOP": "Spaces",
            "XDG_DATA_DIRS": tmp.name + "/system",
            "SPACES_SESSION_MODE": "login",
        }

    def invoke(self, script, *args, message=""):
        return subprocess.run(
            ["gjs", BASE / script, *args],
            input=message,
            capture_output=True,
            text=True,
            timeout=8,
            env=self.env,
        )

    def test_only_eligible_ids_and_fresh_requests(self):
        wrapper = self.home / "Example Tool"
        wrapper.write_text("#!/bin/sh\nexit 1\n")
        wrapper.chmod(0o700)
        for key, extra in {
            "example": "",
            "chatgpt": "",
            "org.spacesos.Spaces": "",
            "org.spacesos.Materials": "",
            "hidden": "Hidden=true",
            "nodisplay": "NoDisplay=true",
            "other": "OnlyShowIn=Other;",
            "missing": "TryExec=not-an-installed-program",
        }.items():
            (self.entries / (key + ".desktop")).write_text(
                f'[Desktop Entry]\nName=Manager fixture\nType=Application\nExec="{wrapper}" %U\n'
                f"Categories=Utility;\n{extra}\n"
            )
        result = self.invoke(
            "catalogue.js", message='{"id":"example","revision":"expired"}\n'
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data, failed, refreshed = map(json.loads, result.stdout.splitlines())

        # Some NixOS builds add system entries even in a private XDG root.
        def fixture_ids(snapshot):
            return {
                a["id"] for a in snapshot["entries"] if a["name"] == "Manager fixture"
            }

        self.assertEqual(fixture_ids(data), {"chatgpt", "example"})
        self.assertTrue(failed["failed"])
        self.assertNotEqual(data["revision"], refreshed["revision"])
        self.env["SPACES_SESSION_MODE"] = "nested"
        data = json.loads(self.invoke("catalogue.js").stdout)
        self.assertEqual(fixture_ids(data), {"example"})

    def test_local_icons_are_optional_and_keyed_by_desktop_id(self):
        icons = self.entries.parent / "SpacesOS/icons"
        icons.mkdir(parents=True)
        for key in ("example", "same-name", "broken", "linked"):
            (self.entries / (key + ".desktop")).write_text(
                "[Desktop Entry]\nType=Application\nName=Example\nExec=true\nIcon=original\n"
            )
        data = (BASE.parent / "dock/assets/notes.png").read_bytes()
        (icons / "example.png").write_bytes(data)
        (icons / "broken.png").write_bytes(data[:64])
        (icons / "linked.png").symlink_to(icons / "example.png")
        result = self.invoke("catalogue.js")
        self.assertEqual(result.returncode, 0, result.stderr)
        snapshot = json.loads(result.stdout)
        self.assertEqual(snapshot["overrides"], {"example": (icons / "example.png").as_uri()})
        originals = [row["icon"] for row in snapshot["entries"] if row["name"] == "Example"]
        self.assertEqual(originals, ["original"] * 4)

    def test_private_collections(self):
        docs = self.home / "Documents"
        docs.mkdir()
        note = docs / "Note.txt"
        note.write_text("private contents")
        state = self.home / ".local/state"
        store = state / "SpacesOS/files-fixture"
        store.mkdir(parents=True)
        grant = store / ".access.json"
        contributions = [
            {"id": "First.txt", "by": "Guest", "when": 1},
            {"id": "Second.txt", "by": "Guest", "when": 2},
            {"id": "Personal.txt", "by": "me", "when": 3},
        ]
        for item in contributions:
            (store / item["id"]).write_text("fixture contents")
        grant.write_text(json.dumps(dict(access=True, contributions=contributions)))
        # Use the system MIME definitions for text thumbnails. This worker
        # never starts an external handler in the fixture.
        self.env.update(
            XDG_STATE_HOME=str(state),
            SPACES_FILES_FIXTURE="1",
            XDG_DATA_DIRS=os.environ.get(
                "XDG_DATA_DIRS", "/run/current-system/sw/share:/usr/share"
            ),
        )

        def start():
            return subprocess.Popen(
                ["gjs", BASE / "folder.js", "--serve"],
                env=self.env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
            )

        def ask(op="view", **kwargs):
            request = dict(
                serial=1,
                relative="Documents",
                context="home",
                location="home",
                browse=True,
                op=op,
            )
            request.update(kwargs)
            proc.stdin.write(json.dumps(request) + "\n")
            proc.stdin.flush()
            response = json.loads(proc.stdout.readline())
            self.assertNotIn("failed", response)
            if request.get("search") and "validate" not in kwargs:
                response.update(json.loads(proc.stdout.readline()))
            return response

        def names(rows):
            return [r["name"] for r in rows]

        with start() as proc:
            listing = ask()
            local = listing["entries"][0]
            self.assertEqual(listing["recent"], [])
            self.assertEqual(names(listing["shared"]), ["Second.txt", "First.txt"])
            first = listing["shared"][1]
            search = ask(search=True, here=True, query="", context="ithos")
            self.assertEqual(
                names(search["results"]), ["First.txt", "Personal.txt", "Second.txt"]
            )
            self.assertEqual(search["recent"], [])
            self.assertEqual(ask("star", ref=local)["recent"], [])
            self.assertEqual(
                ask("preview", ref=local)["preview"]["text"], "private contents"
            )
            self.assertIn("offer", ask("offer", ref=local))
            self.assertIn("error", ask("offer", ref=local, context="ithos"))
            self.assertIn("error", ask("open", ref=local, context="ithos"))
            self.assertIn("error", ask("offer", ref=first))
            folder = next(
                r for r in ask(relative="")["entries"] if r["name"] == "Documents"
            )
            self.assertIn("error", ask("offer", ref=folder))
            ask("preview", ref=first, context="ithos")
            updated = ask("star", ref=first)
            self.assertEqual(names(updated["recent"]), ["First.txt", "Note.txt"])
            self.assertEqual(names(updated["shared"]), ["Second.txt", "First.txt"])
            self.assertEqual(names(updated["favourites"]), ["Note.txt", "First.txt"])
            ask("earlier", ref=first)
        record = store.parent / "files.json"
        self.assertNotIn("contents", record.read_text())
        self.assertEqual(record.stat().st_mode & 0o077, 0)
        with start() as proc:
            self.assertEqual(names(ask()["favourites"]), ["First.txt", "Note.txt"])
            self.assertEqual(names(ask("star", ref=local)["favourites"]), ["First.txt"])
            self.assertTrue(note.is_file())
            ask("star", ref=local)
            hits = ask(search=True, query=".TXT")["results"]
            self.assertEqual(len(hits), 4)
            grant.unlink()
            revoked = ask("validate", preview=first, validate=hits)
            self.assertTrue(revoked["clearPreview"])
            self.assertFalse(revoked["shared"])
            for key in ["favourites", "recent", "validated"]:
                self.assertEqual(names(revoked[key]), ["Note.txt"])
            self.assertIn("error", ask("preview", ref=first))
            note.rename(docs / "Original.txt")
            note.write_text("replacement")
            self.assertEqual(ask()["favourites"], [])
            self.assertIn("error", ask("offer", ref=local))
            note.unlink()
            note.symlink_to(docs / "Original.txt")
            self.assertIn("error", ask("preview", ref=local))

    def test_downloads_are_deliberate_and_private(self):
        import select
        from urllib.parse import unquote

        self.env.update(
            SPACES_KWIN="1",
            XDG_CURRENT_DESKTOP="SpacesKWin",
            XDG_STATE_HOME=str(self.home / ".state"),
            XDG_DATA_DIRS="/run/current-system/sw/share",
        )
        incoming = self.home / "Downloads"
        incoming.mkdir()
        (incoming / "old.txt").write_text("before startup")
        (self.home / "Desktop").mkdir()
        with subprocess.Popen(
            ["dbus-run-session", "--", "gjs", BASE / "folder.js", "--serve"],
            env=self.env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        ) as proc:

            def send(op, context="home", **values):
                proc.stdin.write(
                    json.dumps(
                        dict(
                            op=op,
                            context=context,
                            location=context,
                            serial=1,
                            relative="",
                            browse=True,
                            **values,
                        )
                    )
                    + "\n"
                )
                proc.stdin.flush()

            def reply():
                self.assertTrue(select.select([proc.stdout], [], [], 4)[0])
                return json.loads(proc.stdout.readline())

            send("view")
            start = reply()
            self.assertFalse(start["recent"])
            self.assertNotIn("Desktop", [r["name"] for r in start["entries"]])
            send("destination", name="../escape", token=1)
            self.assertFalse(reply()["url"])
            send("destination", name="old.txt", token=2)
            self.assertEqual(
                unquote(reply()["url"]), unquote((incoming / "old (1).txt").as_uri())
            )
            send("destination", context="ithos", name="old.txt", token=3)
            self.assertFalse(reply()["url"])
            partial = incoming / "browser.part"
            partial.write_text("cancel")
            partial.unlink()
            (incoming / "thumbnail").write_text("ignore")
            send("view")
            self.assertFalse(reply()["recent"])
            partial.write_text("finished")
            send("view", context="ithos")
            self.assertFalse(reply()["recent"])
            partial.rename(incoming / "note.txt")
            self.assertEqual(reply(), {"downloadsChanged": True})
            send("view", context="ithos")
            shared = reply()
            self.assertFalse(shared["recent"] or shared["places"])
            self.assertNotIn("note.txt", json.dumps(shared))
            send("view")
            self.assertEqual([r["name"] for r in reply()["recent"]], ["note.txt"])
            saved = incoming / "old (1).txt"
            saved.write_text("approved")
            send("saved", url=saved.as_uri())
            self.assertEqual(reply(), {"downloadsChanged": True})
            send("saved", url=saved.as_uri())
            send("view")
            self.assertEqual(
                [r["name"] for r in reply()["recent"]], ["old (1).txt", "note.txt"]
            )

    def test_image_headers(self):
        sample = BASE.parent / "dock/assets/bot.png"
        from shutil import copyfile

        copyfile(sample, self.home / "Image.png")
        (self.home / "Broken.png").write_bytes(b"broken")
        self.env["XDG_DATA_DIRS"] = os.environ.get(
            "XDG_DATA_DIRS", "/run/current-system/sw/share:/usr/share"
        )
        self.env["XDG_STATE_HOME"] = str(self.home / ".state")
        rows = json.loads(self.invoke("folder.js").stdout)["entries"]

        def preview(row):
            message = json.dumps(dict(op="preview", ref=row, context="home", serial=1))
            return json.loads(
                self.invoke("folder.js", "--serve", message=message + "\n").stdout
            )

        broken = preview(next(row for row in rows if row["name"] == "Broken.png"))
        self.assertIn("problem", broken["preview"])
        self.assertFalse(broken["recent"])
        image = preview(next(row for row in rows if row["name"] == "Image.png"))[
            "preview"
        ]
        self.assertGreater(image["width"], 0)
        self.assertGreater(image["height"], 0)

    def test_local_navigation(self):
        docs = self.home / "Documents"
        docs.mkdir()
        name = "Notes #1 & 2.txt"
        (docs / name).write_text("private payload")
        (docs / ".hidden").touch()
        (docs / "Empty").mkdir()
        (self.home / "link").symlink_to(docs)
        result = self.invoke("folder.js", "Documents")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("private payload", result.stdout)
        rows = json.loads(result.stdout)["entries"]
        self.assertEqual([r["name"] for r in rows], ["Empty", name])
        self.assertEqual(rows[1]["id"], "Documents/" + name)
        self.assertTrue(rows[0]["directory"])
        empty = self.invoke("folder.js", "Documents/Empty")
        self.assertEqual(json.loads(empty.stdout)["entries"], [])
        for target in ("link", "..", ".local", "/tmp", "Documents/../", "missing"):
            self.assertNotEqual(self.invoke("folder.js", target).returncode, 0)


if __name__ == "__main__":
    unittest.main()
