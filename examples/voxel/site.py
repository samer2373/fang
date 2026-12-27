#!/usr/bin/env python3
"""Makes site/voxel/index.html, the world that can be played on the landing page.

    python3 examples/voxel/site.py          from the top of the repository; needs ./fang and zig (or FANG_CC="/path/to/zig cc")

It is the page of `fang build --target web`, with fewer points to fill, buttons for touch screens, and rest while out of sight."""
import os, shutil, subprocess, tempfile

with tempfile.TemporaryDirectory() as d:
    out = os.path.join(d, "voxel.html")
    subprocess.run(["./fang", "build", "--release", "--target", "web", "examples/voxel/main.fang", "-o", out], check=True)
    page = open(out).read()

def swap(old, new):
    global page
    assert page.count(old) == 1, f"src/web.html has changed: {old}"
    page = page.replace(old, new)

# One core fills every point, so the canvas is at most 960 wide and the browser stretches it. On narrow screens everything is drawn smaller.
swap("const size = () => { const k = devicePixelRatio || 1; return [Math.round(innerWidth * k), Math.round(innerHeight * k), Math.round(k * 1000)]; };",
     "const size = () => { const k = Math.min(devicePixelRatio || 1, 960 / Math.max(innerWidth, innerHeight)); return [Math.round(innerWidth * k), Math.round(innerHeight * k), Math.round(k * Math.min(1, innerWidth / 500) * 1000)]; };")
# Rest while the page does not show it.
swap("const happened = [];", "let resting, rested; const happened = [];")
swap("if (data.event) {", "if (data.rest !== undefined) { if (data.rest) resting ??= new Promise(r => rested = r); else if (resting) { resting = undefined; rested(); } return; } if (data.event) {")
swap("events: async (out, most, ms) => {", "events: async (out, most, ms) => { while (resting) await resting;")
# The wheel scrolls the page unless the mouse is caught.
swap("on(c, 'wheel', e => { e.preventDefault();", "on(c, 'wheel', e => { if (document.pointerLockElement != c) return; e.preventDefault();")
swap("</style>", """
body { background: #171812; color: #f6f6ee; max-width: none; height: 100vh; overflow: hidden; box-sizing: border-box; }
header, details { display: none; } #out { border: 0; } #out:empty::before { content: "Making the world\\2026"; }
#touch { position: fixed; inset: 0; touch-action: none; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; }
#touch button { position: absolute; right: 14px; width: 62px; height: 46px; padding: 0; border: 0; border-radius: 8px; background: #171812b0; color: #f6f6ee; font: 600 14px system-ui, sans-serif; touch-action: none; }
#touch button.on { background: #fa5024; color: #171812; }
#stick { position: absolute; width: 96px; height: 96px; margin: -48px; border: 2px solid #f6f6eea0; border-radius: 50%; pointer-events: none; }
#stick i { position: absolute; left: 28px; top: 28px; width: 36px; height: 36px; border-radius: 50%; background: #f6f6eec0; }
</style>""")
# All cores need two headers that come from sw.js. The first visit loads the page a second time for them; where that does not help, one core does it.
swap("$('go').onclick = run; run();", """$('go').onclick = run;
(async () => {
  const sw = navigator.serviceWorker;
  if (!crossOriginIsolated && sw) try {
    const had = sw.controller, taken = new Promise(r => { sw.addEventListener('controllerchange', r); setTimeout(r, 2000); });
    await sw.register('sw.js'); if (!had) { await taken; if (sw.controller) return location.reload(); }
  } catch { }
  run();
})();""")
page += """<script>
addEventListener('message', e => { if (e.source == parent && e.data && 'rest' in e.data) w.postMessage({ rest: !!e.data.rest }); });
// Touch screens: the left half walks, the right half looks around, and there are buttons for the rest.
if (matchMedia('(pointer: coarse)').matches) new MutationObserver((_, seen) => {
  if (!document.querySelector('canvas')) return; seen.disconnect();
  const tell = (...event) => { while (event.length < 4) event.push(0); w.postMessage({ event }); }, down = new Set;
  const hold = (key, on) => { if (on == down.has(key)) return; on ? down.add(key) : down.delete(key); tell(on ? 1 : 2, key); };
  const pad = document.createElement('div'); pad.id = 'touch'; document.body.append(pad);
  tell(1, 27); tell(2, 27); // the help is about keys: away with it
  const button = (name, bottom, press, release = () => { }) => {
    const b = document.createElement('button'); b.type = 'button'; b.textContent = name; b.style.bottom = bottom + 'px'; pad.append(b);
    b.onpointerdown = e => { e.stopPropagation(); b.setPointerCapture(e.pointerId); b.classList.add('on'); press(); }; b.onpointerup = b.onpointercancel = e => { e.stopPropagation(); b.classList.remove('on'); release(); };
  };
  const again = key => { let t; return [() => { const f = () => { tell(1, key); tell(2, key); }; f(); clearInterval(t); t = setInterval(f, 250); }, () => clearInterval(t)]; };
  button('Jump', 70, () => hold(32, true), () => hold(32, false)); button('Build', 124, ...again(113)); button('Dig', 178, ...again(101));
  let walk, look; const bar = x => Math.floor((x - innerWidth / 2) / (52 * Math.min(1, innerWidth / 500)) + 4.5);
  pad.onpointerdown = e => {
    e.preventDefault(); const i = bar(e.clientX);
    if (e.clientY > innerHeight - 66 * Math.min(1, innerWidth / 500) - 6 && i >= 0 && i < 9) { tell(1, 49 + i); tell(2, 49 + i); return; }
    pad.setPointerCapture(e.pointerId);
    if (e.clientX < innerWidth / 2 && !walk) {
      const s = document.createElement('div'); s.id = 'stick'; s.innerHTML = '<i></i>'; s.style.left = e.clientX + 'px'; s.style.top = e.clientY + 'px'; pad.append(s); walk = { id: e.pointerId, x: e.clientX, y: e.clientY, s };
    } else if (!look) look = { id: e.pointerId, x: e.clientX, y: e.clientY };
  };
  pad.onpointermove = e => {
    if (walk?.id == e.pointerId) {
      const x = e.clientX - walk.x, y = e.clientY - walk.y, k = Math.min(1, 40 / (Math.hypot(x, y) || 1)); walk.s.firstChild.style.transform = `translate(${x * k}px, ${y * k}px)`;
      hold(119, y < -14); hold(115, y > 14); hold(97, x < -14); hold(100, x > 14);
    } else if (look?.id == e.pointerId) { tell(11, Math.round((e.clientX - look.x) * 2500), Math.round((e.clientY - look.y) * 2500)); look.x = e.clientX; look.y = e.clientY; }
  };
  pad.onpointerup = pad.onpointercancel = e => { if (walk?.id == e.pointerId) { walk.s.remove(); walk = undefined; [119, 115, 97, 100].forEach(k => hold(k, false)); } if (look?.id == e.pointerId) look = undefined; };
}).observe(document.body, { childList: true });
</script>
"""
os.makedirs("site/voxel", exist_ok=True)
open("site/voxel/index.html", "w").write(page)
shutil.copy("examples/voxel/sw.js", "site/voxel/sw.js")
print(f"site/voxel/index.html: {len(page) // 1000} KB")
