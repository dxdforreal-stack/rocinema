"""Compile a version 2 screenplay into independent, timed version 1 takes."""
import argparse
import json
import math
from pathlib import Path
import re
import sys

from film import RATE, ROOT, number, require, tts_version, validate, voice_clip

POSES = {"idle", "sit", "point", "nod", "wave", "listen", "relief", "worry"}
LIBRARY = ROOT/"presets/library.json"


def fields(record, allowed, required, context):
    require(isinstance(record, dict) and set(required) <= record.keys() <= set(allowed),
            f"{context}: expected {', '.join(required)}, optional {', '.join(set(allowed)-set(required))}")


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{0,31}", value)


def route(start, end, occupied):
    # If a direct walk passes close to a stationary actor, go around on the open apron.
    dx, dz = end[0]-start[0], end[1]-start[1]
    distance_squared = dx*dx+dz*dz
    require(distance_squared>0, "Distinct marks must have distinct coordinates")
    for x,z in occupied:
        u = ((x-start[0])*dx+(z-start[1])*dz)/distance_squared
        if 0<u<1 and math.hypot(x-start[0]-u*dx,z-start[1]-u*dz)<1.45:
            return [round((start[0]+end[0])/2,3), round(max(start[1],end[1],z)+1.65,3)]
    return [(start[0]+end[0])/2, (start[1]+end[1])/2]


def compile_film(path, library_path=LIBRARY):
    film = json.loads(path.read_text())
    library = json.loads(library_path.read_text())
    fields(film, ("version", "title", "fps", "cast", "scenes", "narratorVoice"),
           ("version", "title", "fps", "cast", "scenes"), "Screenplay")
    fps = film["fps"]
    require(film["version"] == 2 and type(fps) is int and 12 <= fps <= 60
            and isinstance(film["title"], str) and film["title"].strip(), "Expected version 2, title and 12–60 fps")
    require(isinstance(film["cast"], dict) and 1 <= len(film["cast"]) <= 6
            and isinstance(film["scenes"], list) and 1 <= len(film["scenes"]) <= 30, "Use 1–6 actors and 1–30 scenes")
    cast = film["cast"]
    for name, preset in cast.items():
        require(identifier(name) and name.isalnum() and name != "Narrator"
                and preset in library["characters"], f"Unknown character preset or invalid ID for {name}")
    narrator = film.get("narratorVoice", "en-us")
    require(isinstance(narrator, str) and re.fullmatch(r"[A-Za-z0-9_+-]+", narrator), "Invalid narrator voice")
    voices = {name: library["characters"][preset]["voice"] for name, preset in cast.items()}
    voices["Narrator"] = narrator
    tts = tts_version()
    previous = {}
    previous_environment = None
    takes = {}
    elapsed = 0
    for scene in film["scenes"]:
        fields(scene, ("id", "environment", "light", "blocking", "beats"),
               ("id", "environment", "beats"), "Scene")
        scene_id, env = scene["id"], scene["environment"]
        require(identifier(scene_id) and scene_id not in takes, "Scene IDs must be unique identifiers")
        require(env in library["environments"], f"{scene_id}: unknown environment {env}")
        environment = library["environments"][env]
        marks = environment["marks"]
        light = scene.get("light", environment["defaultLight"])
        require(light in library["lights"], f"{scene_id}: unknown lighting preset {light}")
        blocking = scene.get("blocking", {})
        require(isinstance(blocking, dict) and blocking.keys() <= cast.keys(), f"{scene_id}: unknown blocked actor")
        positions = dict(previous) if env == previous_environment else {}
        for actor, mark in blocking.items():
            require(isinstance(mark, str) and mark in marks, f"{scene_id}: unknown mark {mark}")
            positions[actor] = mark
        require(positions, f"{scene_id}: supply blocking when entering a new location")
        require(len(set(positions.values())) == len(positions), f"{scene_id}: actors share a starting mark")
        require(isinstance(scene["beats"], list) and scene["beats"], f"{scene_id}: add at least one beat")
        take = {"version":1, "title":film["title"], "fps":fps, "environment":env,
                "lighting":library["lights"][light], "narratorVoice":narrator,
                "autoChoreography":True, "worldOffset":elapsed if env == previous_environment else 0, "cast":[], "shots":[], "actions":[], "moves":[], "lines":[]}
        for i, (actor, mark) in enumerate(positions.items()):
            x, z = marks[mark]
            take["cast"].append({**library["characters"][cast[actor]], "id":actor,
                                 "x":x, "z":z, "yaw":12 if i%2 == 0 else -12})
        frame = 0
        for index, beat in enumerate(scene["beats"]):
            context = f"{scene_id}, beat {index+1}"
            fields(beat, ("say","walk","pose","hold","camera"), (), context)
            require(any(k in beat for k in ("say","walk","pose","hold")), f"{context}: empty beat")
            hold = beat.get("hold",0)
            require(number(hold) and 0 <= hold <= 45, f"{context}: hold must be 0–45 seconds")
            length = 1.25
            at = frame/fps
            before = [marks[p] for p in positions.values()]
            speaker = None
            if "say" in beat:
                line = beat["say"]
                require(isinstance(line,list) and len(line)==2, f"{context}: say needs [speaker,text]")
                speaker, words = line
                require(speaker in positions.keys() | {"Narrator"} and isinstance(words,str)
                        and 0 < len(words.strip()) <= 380 and "\n" not in words, f"{context}: invalid dialogue")
                seconds = len(voice_clip(voices[speaker],words,tts))/(RATE*2)
                take["lines"].append({"who":speaker,"at":at+.3,"text":words})
                length = max(length,.3+seconds+.45)
            if "walk" in beat:
                walk = beat["walk"]
                require(isinstance(walk,list) and len(walk)==2, f"{context}: walk needs [actor,mark]")
                actor, mark = walk
                require(actor in positions and mark in marks and mark not in positions.values(),
                        f"{context}: walk needs a free destination and a present actor")
                src, dst = marks[positions[actor]], marks[mark]
                via = route(src,dst,[marks[m] for other,m in positions.items() if other!=actor])
                distance = math.dist(src,via)+math.dist(via,dst)
                duration = max(1,distance/1.95)
                take["moves"].append({"who":actor,"at":at+.15,"end":at+.15+duration,
                                      "from":src,"to":dst,"via":via,"distance":distance,
                                      "restYaw":next(c["yaw"] for c in take["cast"] if c["id"]==actor)})
                positions[actor] = mark
                before.append(dst)
                length = max(length, duration+.45)
            beat_frames = math.ceil((length+hold)*fps)
            end = (frame+beat_frames)/fps
            if "pose" in beat:
                pose = beat["pose"]
                require(isinstance(pose,list) and len(pose)==2 and pose[0] in positions and pose[1] in POSES,
                        f"{context}: pose needs [actor,preset]")
                require(pose[1]!="sit" or ("walk" not in beat and "bench" in marks and positions[pose[0]]=="bench"),
                        f"{context}: sit requires the bench mark without a simultaneous walk")
                take["actions"].append({"who":pose[0], "pose":pose[1],"at":at,"end":end})
            camera = beat.get("camera", "establish" if index==0 else "follow" if "walk" in beat else
                              "speaker" if speaker in positions else "two-shot")
            require(camera in library["cameras"], f"{context}: unknown camera {camera}")
            tight = camera == "speaker" and speaker in positions
            focus = marks[positions[speaker]] if tight else [(min(v[i] for v in before)+max(v[i] for v in before))/2 for i in (0,1)]
            preset = library["cameras"][camera]
            def offset(v):
                return [v[0]+focus[0],v[1],v[2]+focus[1]]
            take["shots"].append({"at":at,"move":preset["move"],"fov":preset["fov"],
                                  "from":offset(preset["from"]),"to":offset(preset["to"]),
                                  "look":[focus[0],2.05,focus[1]]})
            frame += beat_frames
        take["duration"] = frame/fps
        require(take["duration"] <= 60, f"{scene_id}: scene exceeds 60 seconds")
        takes[scene_id] = validate(take)
        if env != previous_environment:
            elapsed = 0
        elapsed += take["duration"]
        previous, previous_environment = positions, env
    return takes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screenplay", type=Path)
    parser.add_argument("--library", type=Path, default=LIBRARY)
    parser.add_argument("--scene", help="Emit only this scene")
    args = parser.parse_args()
    takes = compile_film(args.screenplay, args.library)
    print(json.dumps(takes[args.scene] if args.scene else takes, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, KeyError, OSError) as exc:
        sys.exit(str(exc))
