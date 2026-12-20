"""Render the same Luau take offline as a clearly identified 720p animatic."""
import argparse
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw
import json
from film import ROOT, finish, load, prepare, require, run, speech

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--film", type=Path, default=ROOT/"film.json")
    args = parser.parse_args()
    require(not args.output.exists(), "Choose a fresh output")
    f = load(args.film)
    _, cues = speech(f)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as directory:
        tmp = Path(directory).resolve()
        compiled = tmp/"film.json"
        compiled.write_text(json.dumps(prepare(f, cues)))
        run("lune", "run", "tools/project.luau", tmp, compiled, cwd=ROOT)
        for i in range(round(f["duration"] * f["fps"])):
            img = Image.new("RGB", (1920,1080), "#edb19c")
            draw = ImageDraw.Draw(img)
            path = tmp / f"{i:05}.json"
            for rgb, coords in json.loads(path.read_bytes()):
                color = (rgb >> 16, rgb >> 8 & 255, rgb & 255)
                xy = [round(v * 1.5) for v in coords]
                if len(xy) == 4:
                    draw.ellipse(xy, fill=color)
                else:
                    draw.polygon(xy, fill=color)
            img.resize((1280,720), Image.Resampling.LANCZOS).save(
                tmp / f"frame-{i:05}.jpg", quality=95, subsampling=0)
        finish(tmp, args.output, film=f)

if __name__ == "__main__":
    main()
