"""Corroborate one local proposal. Only arguments in the request can be used."""

import re


def normalized(request):
    text = " ".join(request.casefold().replace("’", "'").replace("‑", "-").split())
    text = text.rstrip("?.!").removesuffix(" please").strip(" ,")
    return re.sub(
        r"^(?:(?:please|can you|would you|could you|would you mind|i'd like you to) +)+",
        "",
        text,
    )


def channel(request):
    text = normalized(request)
    sound = re.search(r"\b(volume|sound|audio|louder|quieter|softer)\b", text)
    light = re.search(
        r"\b(brightness|brighten|dim|brighter|dimmer|display|screen)\b", text
    )
    if bool(sound) != bool(light):
        return "volume" if sound else "brightness"
    return None


def validate(request, proposal, followup=False):
    """Return a settings operation or leave validated dock reads/resizes to Store."""
    if not isinstance(proposal, dict) or type(proposal.get("op")) is not str:
        raise ValueError("I couldn’t read that request. Try one setting at a time.")
    op = proposal["op"]
    text = normalized(request)

    def matches(pattern):
        return re.fullmatch(pattern, text)

    if set(proposal) == {"op"}:
        if op == "read" and matches(
            r"dock (?:height|size)|(?:what(?:'s| is)?|show|tell me|how).*(?:dock|height|size|tall).*"
        ):
            return None
        if op == "help" and matches(
            r"(?:what can (?:you|i) (?:change|do|adjust|control)|show (?:me )?(?:the )?(?:available )?(?:controls|options))(?: here)?"
        ):
            return ("help",)
        if op == "list" and matches(
            r"(?:show|list|what's on) (?:me )?(?:my |the )?(?:home )?(?:dock|tools)(?: apps| shortcuts)?"
        ):
            return ("list",)
        if op == "undo" and matches(
            r"(?:undo|revert|reverse|roll back|take back)(?: (?:that|it|this|the last change|my last change|your last change|what you just did))?"
        ):
            return ("undo", "")
    if (
        op == "set"
        and set(proposal) == {"op", "height"}
        and type(proposal["height"]) is int
    ):
        px = str(proposal["height"])
        if matches(
            r"(?:make|change|set|resize|increase|decrease|adjust|shrink|raise|lower) (?:the |my )?dock(?: size| height)? (?:to |to be |at )?"
            + px
            + r"(?: ?(?:px|pixels?))?(?: high| tall)?"
        ) or (
            followup
            and matches(
                r"(?:actually,? |instead,? )?(?:use |try |set it to |make it )?"
                + px
                + r"(?: ?(?:px|pixels?))?(?: instead)?"
            )
        ):
            return None
    if op in ("add", "remove", "move") and set(proposal) == (
        {"op", "app", "before"} if op == "move" else {"op", "app"}
    ):
        names = [proposal["app"]] + ([proposal["before"]] if op == "move" else [])
        if all(type(n) is str and n.strip() and len(n) <= 64 for n in names):
            app = re.escape(names[0].casefold())
            dest = r"(?:my |the )?(?:home )?(?:dock|tools)(?: sub-dock)?"
            if (
                op == "add"
                and matches(
                    r"(?:add|put|place|pin|keep) " + app + r" (?:in|on|onto|to) " + dest
                )
                or op == "remove"
                and matches(
                    r"(?:unpin|remove|take) " + app + r" (?:off|from|out of) " + dest
                )
                or op == "move"
                and matches(
                    r"(?:put|place|move|position|reorder) "
                    + app
                    + r" (?:before|ahead of|in front of) "
                    + re.escape(names[1].casefold())
                    + r"(?: (?:in|on) "
                    + dest
                    + r")?"
                )
            ):
                return (op, *names)
    if set(proposal) == {"op", "value"}:
        value = proposal["value"]
        if op == "page" and type(value) is str:
            topics = {
                "wifi": r"wi-?fi|wireless",
                "audio": "audio|sound|volume",
                "bluetooth": "bluetooth",
                "quick": "quick",
            }
            if value in topics and matches(
                r"(?:open|show|show me|take me to|bring up|go to|pull up) (?:the |my )?(?:"
                + topics[value]
                + r") (?:panel|controls|settings|preferences)"
            ):
                return ("page", value)
        if (
            op == "clock"
            and type(value) is int
            and value in (12, 24)
            and matches(
                r"(?:change|use|switch|set|show)(?: (?:my |the )?(?:clock|time))?(?: to)? (?:a )?"
                + str(value)
                + r"[ -]hour(?: time| clock| format)?"
            )
        ):
            return ("clock", value)
        if (
            op == "motion"
            and type(value) is bool
            and matches(
                r"(?:use less animation|turn animations off|reduce animations|turn reduce motion on)"
                if value
                else r"(?:restore animations|turn animations on|turn reduce motion off)"
            )
        ):
            return ("motion", value)
        if op in ("brightness", "volume") and op == channel(text):
            target = r"(?:the |my )?" + (
                r"(?:sound|volume|audio)(?: level)?"
                if op == "volume"
                else r"(?:(?:display |screen )?brightness|display|screen)"
            )
            if type(value) is int and matches(
                r"(?:set|adjust|change|put|bring) "
                + target
                + r" (?:to|at) "
                + str(value)
                + r"(?: ?%| percent)?"
            ):
                return (op, value)
            if value in ("up", "down"):
                up = value == "up"
                direction = (
                    r"(?:raise|increase|turn up|bump up)"
                    if up
                    else r"(?:lower|decrease|turn down|reduce)"
                )
                adjective = (
                    ("louder" if up else "quieter|softer")
                    if op == "volume"
                    else ("brighter" if up else "dimmer")
                )
                bit = r"(?: a little| a bit| slightly| a little bit)?"
                if (
                    matches(direction + " " + target + bit)
                    or matches(r"(?:turn|nudge|bump) " + target + " " + value + bit)
                    or matches(
                        r"make (?:"
                        + target
                        + "|it)"
                        + bit
                        + " (?:"
                        + adjective
                        + ")"
                        + bit
                    )
                    or (
                        op == "brightness"
                        and matches(("brighten" if up else "dim") + " " + target + bit)
                    )
                ):
                    return (op, value)
    raise ValueError(
        "Which single setting or app should I change? Try “What can you change?”"
    )
