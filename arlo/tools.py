"""The private Home catalogue contains display names and IDs, never launch commands."""

from store import TOOLS


class Catalogue:
    def __init__(self, snapshot):
        self.generation = snapshot["generation"]
        self.apps = {app["id"]: app["name"] for app in snapshot["entries"]}
        self.defaults = snapshot["defaults"]

    def order(self, store):
        pins = store.control(TOOLS)[0]
        return self.defaults if pins is None else pins

    def matches(self, name):
        name = name.casefold()
        exact = [key for key, label in self.apps.items() if label.casefold() == name]
        return exact or [
            key for key, label in self.apps.items() if name in label.casefold()
        ]

    def edit(self, store, revision, app, action, before=None, task=None):
        saved, current, _ = store.control(TOOLS)
        if type(revision) is not int or revision != current:
            raise ValueError("Tools has changed. Try again.")
        if app not in self.apps:
            raise ValueError("That app is no longer available in Apps.")
        order = self.order(store)
        pins = [key for key in order if key != app]
        name = self.apps[app]
        if action == "remove":
            if app not in order:
                return f"{name} isn’t in Home → Tools."
            result = f"Removed {name} from Home → Tools."
        elif action in ("place", "add", "move"):
            if action == "add" and app in order:
                return f"{name} is already in Home → Tools."
            if action == "move" and app not in order:
                raise ValueError(f"Add {name} to Tools first.")
            if before is not None and (before not in pins or before not in self.apps):
                raise ValueError("Choose another pinned app as the destination.")
            pins.insert(len(pins) if before is None else pins.index(before), app)
            # A drop in the same visible gap must not reorder hidden pins.
            if [i for i in pins if i in self.apps] == [
                i for i in order if i in self.apps
            ]:
                return f"{name} is already there."
            result = (
                f"Moved {name} in Home → Tools."
                if app in order
                else f"Added {name} to Home → Tools."
            )
        else:
            raise ValueError("Unknown Tools edit.")
        store.change(TOOLS, pins, saved, task)
        return result
