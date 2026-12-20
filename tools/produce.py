"""Render a screenplay locally, reusing completed takes when their inputs match."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from film import CACHE, ROOT, probe, require, run, speech, tts_version, write_wav
from render import render_take
from screenplay import LIBRARY, compile_film


def engine_signature():
    paths = sorted((ROOT/"src").glob("*.luau"))
    paths += [ROOT/"default.project.json"]
    paths += [ROOT/"tools"/name for name in ("render.py","film.py","studio-take.luau","open-place.sh")]
    digest = hashlib.sha256(tts_version())
    for p in paths:
        digest.update(p.name.encode()+b"\0"+p.read_bytes())
    return digest.hexdigest()


def scene_key(take, signature, quality, gpu):
    return hashlib.sha256(json.dumps([take,signature,quality,gpu],sort_keys=True).encode()).hexdigest()


def validate_video(path, frames, fps):
    report = probe(path)
    video, sound = report["streams"]
    require(video["codec_name"] == "h264" and sound["codec_name"] == "aac"
            and int(video["nb_frames"]) == frames
            and abs(float(video["start_time"])-float(sound["start_time"])) < .002
            and abs(float(report["format"]["duration"])-frames/fps) < .06,
            "Rendered file has the wrong duration, stream alignment, frame count or codecs")
    return video["width"], video["height"]


def assemble(pairs, output):
    films = [film for film, _ in pairs]
    fps = films[0]["fps"]
    sizes = {validate_video(clip, round(film["duration"]*fps), fps) for film,clip in pairs}
    require(len(sizes)==1, "Scene dimensions differ. Render all scenes with the same fixed quality mode.")
    frames = sum(round(f["duration"]*fps) for f in films)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        tmp = Path(folder)
        inputs = ["ffconcat version 1.0"]
        score = bytearray()
        for i, (film, clip) in enumerate(pairs):
            local = tmp/f"scene-{i}.mp4"
            # Keep AAC encoder priming out of the concat demuxer timestamps.
            run("ffmpeg","-nostdin","-v","error","-i",clip,"-map","0:v:0","-c:v","copy",local)
            inputs.extend((f"file {local.name}", f"duration {film['duration']:.9f}"))
            score.extend(speech(film)[0])
        (tmp/"scenes.ffconcat").write_text("\n".join(inputs)+"\n")
        write_wav(tmp/"voices.wav",score)
        target = tmp/"film.mp4"
        run("ffmpeg","-nostdin","-v","error","-f","concat","-safe","1","-i","scenes.ffconcat",
            "-i","voices.wav","-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac",
            "-b:a","112k","-movflags","+faststart",target,cwd=tmp)
        width,height = validate_video(target,frames,fps)
        run("ffmpeg","-nostdin","-v","error","-xerror","-i",target,"-f","null","-")
        os.link(target,output)
        print(f"{output.name}: {len(pairs)} scenes, {width}×{height}, {frames} frames, {frames/fps:.3f}s", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screenplay", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--scene", help="Render and export just one scene")
    parser.add_argument("--library", type=Path, default=LIBRARY)
    parser.add_argument("--gpu", default=os.getenv("ROCINEMA_GPU",""))
    parser.add_argument("--quality", choices=("native720","native1080","fallback"), default="fallback")
    parser.add_argument("--refresh", action="store_true", help="Re-record the selected scene")
    args = parser.parse_args()
    require(not args.refresh or args.scene, "Use --refresh with --scene")
    dest = args.output.resolve()
    require(dest.suffix.lower()==".mp4" and not dest.exists(),"Choose a fresh MP4 output")
    takes = compile_film(args.screenplay,args.library)
    require(not args.scene or args.scene in takes, "Unknown scene ID")
    selected = [(args.scene,takes[args.scene])] if args.scene else list(takes.items())
    cache = CACHE/"scenes"
    cache.mkdir(parents=True,exist_ok=True)
    signature = engine_signature()
    with (CACHE/"capture.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        pairs = []
        for scene, film in selected:
            path = cache/(scene_key(film,signature,args.quality,args.gpu)+".mp4")
            if args.refresh or not path.exists():
                print(f"Recording {scene} ({film['duration']:.2f}s)",flush=True)
                with tempfile.TemporaryDirectory(dir=cache) as temp:
                    take = Path(temp)/"take.mp4"
                    render_take(film,take,args.gpu,args.quality)
                    take.replace(path)
            else:
                print(f"Reusing {scene}",flush=True)
            pairs.append((film,path))
        assemble(pairs,dest)


if __name__=="__main__":
    try:
        main()
    except BlockingIOError:
        sys.exit("Another RoCinema capture is active")
    except (TypeError,ValueError,RuntimeError,OSError,KeyError,subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
