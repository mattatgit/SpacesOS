"""Make a private, offline review sheet from unmodified disposable captures."""

from pathlib import Path
import sys
import base64

root = Path(sys.argv[1])
target = Path(sys.argv[2])
labels = {
    "baseline": "labwc · fallback",
    "scene": "labwc · SceneFX",
    "kwin": "KWin · 6.8.4",
}
frames = {
    "active": "Streaming",
    "next": "Next sample",
    "first": "Arrival",
    "cancel": "Cancel",
    "resize": "64 px",
    "dismiss": "Dismiss",
    "shared": "Shared Space",
    "menu": "Menu",
    "move0": "Drag out",
    "move1": "Drag back",
    "wallpaper": "Wallpaper",
}
with target.open("w") as page:
    page.write("""<!doctype html><html lang="en"><meta charset="UTF-8">
<title>Spaces · Live blur comparison</title>
<style>
body{margin:3vw;background:#161817;color:#fafafa;font:16px system-ui}h1{font-weight:550;letter-spacing:-1px}
button{padding:8px 12px;margin:3px;color:inherit;border:1px solid #4a514d;border-radius:8px;background:none;cursor:pointer}
button[aria-pressed=true]{background:#def1c9;color:#183e26}section{display:grid;grid-template-columns:repeat(3,1fr);gap:1vw}
[hidden]{display:none}img{width:100%;cursor:zoom-in}img.large{position:fixed;inset:0;margin:auto;max-height:95vh;width:auto;max-width:98vw;box-shadow:0 0 0 100vw #000c;cursor:zoom-out}p{color:#c3cdc7}
</style><h1>Spaces · Live blur comparison</h1>
<p>Same dock and simulated conversation at 150%. Compare the moving text behind each surface and in the gaps. Select a capture to see it at full size.</p>""")
    for key, label in frames.items():
        page.write(
            f'<button data-key="{key}" aria-pressed="{str(key == "active").lower()}">{label}</button>'
        )
    for key, label in frames.items():
        page.write(f'<section id="{key}" {"" if key == "active" else "hidden"}>')
        for name, caption in labels.items():
            data = base64.b64encode(
                (root / name / (key + ".png")).read_bytes()
            ).decode()
            page.write(
                f'<div><h3>{caption}</h3><img alt="{caption} · {label}" src="data:image/png;base64,{data}"></div>'
            )
        page.write("</section>")
    page.write("""<p>Separate nested runs. Scroll position and animation timing vary slightly. Only disposable content is shown.</p>
<script>
for (const button of document.querySelectorAll("button")) button.onclick=()=>{
 for (const b of document.querySelectorAll("button")) b.setAttribute("aria-pressed",String(b===button))
 for (const s of document.querySelectorAll("section")) s.hidden=s.id!==button.dataset.key
}
for (const img of document.images) img.onclick=()=>img.classList.toggle("large")
document.onkeydown=e=>{if(e.key==="Escape") document.querySelector("img.large")?.classList.remove("large")}
</script></html>""")
