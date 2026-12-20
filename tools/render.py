"""Build an isolated Vinegar place, record its Studio viewport, and export a film."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from io import BytesIO

from PIL import Image

from film import CACHE, ROOT, finish, load, prepare, require, run, speech

FFMPEG = ("ffmpeg", "-nostdin", "-v", "error")
SCALE = "1280:720"


def output(*args):
    return run(*args, stdout=subprocess.PIPE).stdout


def wait_for(probe, seconds, message):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = probe()
        if result is not None:
            return result
        time.sleep(.3)
    raise RuntimeError(message)


def studio_window(place):
    for row in output("wmctrl", "-lx").decode().splitlines():
        columns = row.split(maxsplit=4)
        if len(columns) < 5:
            continue
        xid, _, wm_class, _, title = columns
        if "robloxstudiobeta" in wm_class.lower() and title.replace("* - Roblox Studio", "- Roblox Studio").rstrip().endswith(f"\\{place.name} - Roblox Studio"):
            return xid
    return None


def xgrab(display, xid, fps):
    return ["-f", "x11grab", "-draw_mouse", "0", "-window_id", str(int(xid, 16)),
            "-framerate", str(fps), "-i", display]


def read_gate(display, xid):
    frame = subprocess.run([*FFMPEG, *xgrab(display, xid, 12), "-frames:v", "1",
                            "-threads", "1", "-c:v", "ppm", "-f", "image2pipe", "-"],
                           capture_output=True, timeout=5)
    if frame.returncode:
        return None
    rgb = Image.open(BytesIO(frame.stdout)).convert("RGB")
    # The subtractive mask ignores white/pink UI pixels and can include holes left by CoreGui.
    mask = rgb.convert("L", (.5, -1, .5, 0)).point(lambda value: 255 if value >= 230 else 0)
    gate = mask.getbbox()
    if gate is None:
        return None
    x1, y1, x2, y2 = gate
    patch = mask.crop(gate).resize((1, 1), Image.Resampling.BOX)
    if x2-x1 < 320 or y2-y1 < 200 or patch.getpixel((0, 0)) < 220:
        return None
    return gate, mask


def crop_filter(calibration, quality="fallback"):
    (left, top, right, bottom), mask = calibration
    if quality != "fallback":
        native_sizes = [(1920,1080), (1280,720)]
        if quality != "auto":
            native_sizes = [native_sizes[quality == "native720"]]
        for width, height in native_sizes:
            cx, cy = (left+right-width)//2, (top+bottom-height)//2
            xs = range(left+(left%2), right-width+1, 2)
            ys = range(top+(top%2), bottom-height+1, 2)
            if not xs or not ys:
                continue
            # Test the center first, then sample the feasible origins every 8 pixels.
            xs = set(xs[::4]) | {xs[-1], cx-cx%2}
            ys = set(ys[::4]) | {ys[-1], cy-cy%2}
            for x, y in sorted(((x,y) for x in xs for y in ys),
                               key=lambda p: abs(p[0]-cx)+abs(p[1]-cy)):
                if mask.crop((x,y,x+width,y+height)).getextrema() == (255,255):
                    print(f"Native capture {width}×{height} pixels", flush=True)
                    return f"crop={width}:{height}:{x}:{y},setsar=1"
        require(quality == "auto",
                f"No unobstructed {quality[6:]}p region in {right-left}×{bottom-top} viewport")
    # Prefer framing near the optical center. Search nearby positions if Studio
    # puts a navigation overlay inside that rectangle.
    cx, cy = (left+right)/2, (top+bottom)/2
    candidates = []
    for units in range(min((right-left)//32, (bottom-top)//18), 7, -1):
        width, height = 32*units, 18*units
        for x in range(left, right-width+1, 16):
            for y in range(top, bottom-height+1, 12):
                dx, dy = abs(x+width/2-cx), abs(y+height/2-cy)
                cost = 2*dx + 1.5*dy - width
                candidates.append((cost, x, y, width, height))
    for _, x, y, width, height in sorted(candidates):
        if mask.crop((x, y, x+width, y+height)).getextrema() == (255, 255):
            print(f"Clean source crop {width}×{height} pixels", flush=True)
            return f"crop={width}:{height}:{x}:{y},scale={SCALE}:flags=lanczos,setsar=1"
    raise ValueError("No clean 16:9 crop. Expand the viewport or hide Studio’s View Selector.")


def slate_index(clip, duration, fps):
    pixels = output(*FFMPEG, "-i", clip, "-vf", "crop=iw/2:ih/2,scale=8:8",
                    "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
    size = 8*8*3
    require(len(pixels) % size == 0, "Incomplete slate probe")
    colors = []
    for offset in range(0, len(pixels), size):
        frame = pixels[offset:offset+size]
        r, g, b = [sum(frame[i::3])//64 for i in range(3)]
        colors.append("start" if r>205 and g<45 and b>205 else
                      "end" if r<45 and g>205 and b>205 else "scene")
    for i in range(3, len(colors)-2):
        if colors[i-3:i] == ["start"]*3 and colors[i:i+3] == ["scene"]*3:
            end = i + round(duration * fps)
            # A quarter-second final pose lets the recorder collect every scheduled frame.
            first_end = next((j for j in range(i, len(colors)) if colors[j:j+3] == ["end"]*3), None)
            require(first_end is not None and end <= first_end <= end + round(.65*fps),
                    "The end slate is missing or the take lost frames")
            require(all(c == "scene" for c in colors[i:end]), "A capture slate interrupted the take")
            return i
    raise ValueError("The recording never showed the opening slate followed by the scene")


def build(film, folder):
    place = folder/f"RoCinema-{folder.name}.rbxl"
    asset_dir = CACHE/"places"
    asset_dir.mkdir(exist_ok=True)
    film_json = json.dumps(film,sort_keys=True)
    digest = hashlib.sha256(film_json.encode()+output("rojo","--version"))
    inputs = [ROOT/"default.project.json", *sorted((ROOT/"src").glob("*.luau"))]
    for source in inputs:
        digest.update(source.name.encode()+b"\0"+source.read_bytes())
    packed = asset_dir/(digest.hexdigest()+".rbxl")
    if not packed.exists():
        shutil.copytree(ROOT/"src", folder/"src")
        shutil.copy2(ROOT/"default.project.json", folder/"default.project.json")
        (folder/"film.json").write_text(film_json)
        run("rojo", "build", "-o", place, cwd=folder)
        os.link(place,packed)
    else:
        shutil.copy2(packed,place)
    shutil.copy2(ROOT/"tools/studio-take.luau", folder/"studio-take.luau")
    return place


def record(place, filename, film, gpu, launch_log, quality="fallback"):
    display = os.environ.get("DISPLAY")
    require(display, "Run the Studio renderer from the GNOME desktop session")
    with launch_log.open("wb") as log:
        subprocess.Popen([ROOT/"tools/open-place.sh", place, place.parent/"studio-take.luau"],
                         env={**os.environ, "ROCINEMA_GPU": gpu},
                         stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                         start_new_session=True)
    xid = wait_for(lambda: studio_window(place), 110, f"Studio did not open this take. See {launch_log}")
    run("wmctrl", "-ia", xid)
    gate = wait_for(lambda: read_gate(display,xid), 30,
                    f"Studio did not expose the film slate. See {launch_log}")
    if quality != "fallback":
        # Studio restores its layout on startup. Send the request after the slate
        # is visible, when the actual editing window has completed initialization.
        run("wmctrl", "-ir", xid, "-b", "add,maximized_vert,maximized_horz")
        time.sleep(1.3)
        gate = wait_for(lambda: read_gate(display,xid), 6, "Slate lost after maximizing Studio")
    print("Studio viewport ready. Recording the isolated take.", flush=True)
    fps = max(30, film["fps"])
    cmd = [*FFMPEG, *xgrab(display, xid, fps), "-vf", crop_filter(gate,quality),
           "-an", "-c:v", "libx264", "-threads", "4", "-preset", "ultrafast", "-crf", "13",
           "-pix_fmt", "yuv420p", "-r", str(fps), "-fps_mode", "cfr",
           "-t", str(film["duration"]+17), filename]
    result = subprocess.run(cmd, stderr=subprocess.PIPE, timeout=film["duration"]+26)
    if result.returncode and not filename.exists():
        raise RuntimeError(result.stderr.decode(errors="replace"))
    return slate_index(filename, film["duration"], fps) / fps


def render_take(film, dest, gpu, quality="fallback"):
    _, cues = speech(film)
    # Keep troubleshooting logs and the actual reviewed capture in the take cache.
    folder = Path(tempfile.mkdtemp(prefix="take-", dir=CACHE))
    place = build(prepare(film, cues), folder)
    clip = folder/"recording.mkv"
    start = record(place, clip, film, gpu, folder/"vinegar.log", quality)
    finish(clip, dest, start, film=film)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--film", type=Path, default=ROOT/"film.json")
    parser.add_argument("--gpu", default=os.environ.get("ROCINEMA_GPU", ""),
                        help="Optional DXVK device name substring, e.g. 680M")
    parser.add_argument("--quality", choices=("auto","native720","native1080","fallback"), default="fallback")
    args = parser.parse_args()
    dest = args.output.resolve()
    require(dest.suffix.lower() == ".mp4" and not dest.exists(), "Use a fresh .mp4 destination")
    film = load(args.film)
    CACHE.mkdir(exist_ok=True)
    with (CACHE/"capture.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        render_take(film, dest, args.gpu, args.quality)


if __name__ == "__main__":
    try:
        main()
    except BlockingIOError:
        sys.exit("Another RoCinema capture is active")
    except (ValueError, RuntimeError, OSError, KeyError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
