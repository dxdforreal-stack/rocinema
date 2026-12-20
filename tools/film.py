"""Validate the shot list, synthesize timed speech and finish a clean video take."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import wave

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache"
RATE = 22050


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def load(path=ROOT / "film.json"):
    f = json.loads(path.read_text())
    return validate(f)


def validate(f):
    require(f["version"] == 1, "Unsupported film version")
    duration, fps = f["duration"], f["fps"]
    require(number(duration) and 0 < duration <= 300, "Duration must be in (0, 300] seconds")
    require(type(fps) is int and 1 <= fps <= 60 and math.isclose(duration*fps, round(duration*fps), rel_tol=0, abs_tol=1e-8),
            "Use 1–60 fps and a whole number of output frames")
    require(type(f.get("autoChoreography", False)) is bool, "autoChoreography must be a boolean")
    require("speechCues" not in f, "speechCues is generated from local voice timings")
    cast = set()
    def voice(v):
        require(isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_+-]+", v), "Invalid voice")
    voice(f["narratorVoice"])
    for c in f["cast"]:
        require(isinstance(c["id"], str) and c["id"].isalnum() and c["id"] != "Narrator"
                and c["id"] not in cast, "Use unique alphanumeric cast IDs")
        cast.add(c["id"])
        voice(c["voice"])
        require(number(c["x"]) and number(c["yaw"]), "Invalid actor position")
        for key in ("skin", "hat", "coat"):
            require(re.fullmatch(r"[a-fA-F0-9]{6}", c[key]), "Invalid palette")
    require(f["shots"] and f["shots"][0]["at"] == 0, "First shot must start at zero")
    prev = -1
    for shot in f["shots"]:
        require(number(shot["at"]) and prev < shot["at"] < duration, "Unordered shot")
        prev = shot["at"]
        require(shot["move"] in ("arc", "truck", "dolly") and number(shot["fov"])
                and 1 < shot["fov"] < 120, "Unknown move or invalid field of view")
        for key in ("from", "to", "look"):
            require(len(shot[key]) == 3 and all(map(number, shot[key])), "Invalid vector")
        require(shot["look"] not in (shot["from"], shot["to"]), "Camera coincides with target")
    for a in f["actions"]:
        require(a["who"] in cast and a["pose"] in ("point", "listen", "nod", "wave", "sit", "relief", "worry", "idle")
                and number(a["at"]) and number(a["end"]) and 0 <= a["at"] < a["end"] <= duration,
                "Invalid actor action")
    prev = -1
    for line in f["lines"]:
        require(line["who"] in cast | {"Narrator"} and isinstance(line["text"], str)
                and line["text"].strip() and number(line["at"]) and prev < line["at"] < duration
                and line["at"] >= 0, "Invalid or unordered speech cue")
        prev = line["at"]
    return f


def voice_clip(voice, words, version):
    CACHE.mkdir(exist_ok=True)
    key = hashlib.sha256(version + json.dumps([voice, 157, words]).encode()).hexdigest()
    cached = CACHE / (key + ".wav")
    if not cached.exists():
        with tempfile.NamedTemporaryFile(dir=CACHE, suffix=".wav") as tmp:
            run("espeak-ng", "-v", voice, "-s", "157", "-w", tmp.name, "--stdin", input=words.encode())
            with wave.open(tmp.name) as wav:
                require(wav.getnframes() > 0, "Empty voice clip")
            try:
                os.link(tmp.name, cached)
            except FileExistsError:
                pass
    with wave.open(str(cached)) as wav:
        require((wav.getnchannels(), wav.getframerate(), wav.getsampwidth()) == (1, RATE, 2),
                "Unexpected eSpeak sample format")
        return wav.readframes(wav.getnframes())


def tts_version():
    return run("espeak-ng", "--version", capture_output=True).stdout


def speech(f):
    CACHE.mkdir(exist_ok=True)
    voices = {c["id"]: c["voice"] for c in f["cast"]}
    voices["Narrator"] = f["narratorVoice"]
    version = tts_version()
    score = bytearray(round(f["duration"] * RATE) * 2)
    captions = []
    prev_end = 0
    for line in f["lines"]:
        data = voice_clip(voices[line["who"]], line["text"], version)
        start = round(line["at"] * RATE) * 2
        end = start + len(data)
        require(start >= prev_end and end <= len(score), "Speech overlaps another line or the end of the film")
        score[start:end] = data
        prev_end = end
        captions.append((line, end / (2 * RATE)))
    return score, captions


def prepare(film, cues):
    """Attach measured speech windows for optional conversational blocking."""
    if not film.get("autoChoreography"):
        return film
    windows = [{"who": line["who"], "at": line["at"], "end": end}
               for line, end in cues if line["who"] != "Narrator"]
    return {**film, "speechCues": windows}


def write_wav(path, score):
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", ""))
        wav.writeframes(score)


def probe(path):
    return json.loads(run("ffprobe", "-v", "error", "-show_streams", "-show_format",
                          "-of", "json", path, capture_output=True).stdout)


def stamp(t):
    ms = round(t * 1000)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


def finish(source, dest, start=0.0, *, film=None):
    f = load() if film is None else film
    require(not dest.exists() and dest.suffix.lower() == ".mp4", "Use a fresh .mp4 output path")
    require(number(start) and start >= 0, "Invalid take offset")
    score, cues = speech(f)
    frames = round(f["duration"] * f["fps"])
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        tmp = Path(tmp)
        write_wav(tmp / "speech.wav", score)
        subs = []
        for i, (line, end) in enumerate(cues):
            next_at = cues[i+1][0]["at"] if i+1 < len(cues) else f["duration"]
            until = min(end + .25, next_at)
            subs.append(f"{i+1}\n{stamp(line['at'])} --> {stamp(until)}\n{line['who']}: {line['text']}\n")
        (tmp / "captions.srt").write_text("\n".join(subs))
        style = "FontName=DejaVu Sans,FontSize=15,Bold=1,Outline=1.5,Shadow=0,MarginV=10"
        vf = f"fps={f['fps']},scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1"
        if cues:
            vf += f",subtitles=captions.srt:force_style='{style}'"
        movie = tmp / "finished.mp4"
        if source.is_dir():
            input_args = ["-framerate", str(f["fps"]), "-i", (source/"frame-%05d.jpg").resolve()]
        else:
            input_args = ["-ss", str(start), "-i", source.resolve()]
        run("ffmpeg", "-nostdin", "-v", "error", *input_args,
            "-i", "speech.wav", "-map", "0:v:0", "-map", "1:a:0", "-vf", vf,
            "-t", str(f["duration"]), "-c:v", "libx264", "-crf", "18", "-preset", "fast",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "112k", "-movflags", "+faststart",
            movie.resolve(), cwd=tmp)
        streams = probe(movie)["streams"]
        v, a = streams
        require(v["codec_name"] == "h264" and int(v["nb_frames"]) == frames
                and a["codec_name"] == "aac" and abs(float(a["duration"])-f["duration"]) < .045,
                "Incomplete capture or incorrect audio/video length")
        run("ffmpeg", "-v", "error", "-xerror", "-i", movie, "-f", "null", "-")
        os.link(movie, dest)
        print(f"{dest.name}: {v['width']}x{v['height']} | {frames} frames | {f['duration']}s | H.264 + AAC")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    cmds = ap.add_subparsers(dest="cmd", required=True)
    cmds.add_parser("check")
    snd = cmds.add_parser("speech")
    snd.add_argument("output", type=Path)
    exp = cmds.add_parser("finish")
    exp.add_argument("take", type=Path)
    exp.add_argument("output", type=Path)
    exp.add_argument("--start", type=float, default=0)
    args = ap.parse_args()
    if args.cmd == "finish":
        finish(args.take, args.output, args.start)
    elif args.cmd == "check":
        f = load()
        _, cues = speech(f)
        print(f"{len(f['cast'])} actors, {len(f['shots'])} shots, {len(cues)} measured voice cues")
    else:
        score, _ = speech(load())
        with args.output.open("xb") as out, wave.open(out, "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", ""))
            wav.writeframes(score)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as err:
        sys.exit(str(err))
