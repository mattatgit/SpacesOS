"""Disposable stream fixture. Only the test package substitutes this entry point."""

import service


class Simulated:
    registration = {}
    key = "demo"

    def __init__(self, directory):
        pass

    def connect(self, new, selected):
        self.key = "demo"

    def disconnect(self):
        self.key = ""

    def stream(self, key, messages, stop):
        yield "model", "Simulation"
        reply = "A tram crosses the bridge. The river reflects the lights of the city. "
        if len(messages) > 1:
            reply = "The tram in the previous answer crossed a bridge. "
        for word in (reply * 5).split():
            if stop.wait(0.09):
                return
            yield "delta", word + " "


service.chatgpt.Account = Simulated
service.main()
