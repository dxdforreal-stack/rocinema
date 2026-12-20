"""Capture the isolated local place via the registered Roblox Studio stdio bridge."""
import argparse
import base64
import hashlib
import fcntl
import json
import os
from pathlib import Path, PureWindowsPath
import queue
import subprocess
import sys
import threading
import time
import tomllib

from film import CACHE, ROOT, finish, load, require, speech


class Studio:
    def __init__(self, config):
        with config.open("rb") as file:
            bridge = tomllib.load(file)["mcp_servers"]["Roblox_Studio"]
        self.process = subprocess.Popen([bridge["command"], *bridge.get("args", [])],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, cwd=bridge.get("cwd"),
                                        env={**os.environ, **bridge.get("env", {})})
        self.messages = queue.Queue()
        self.sequence = 0
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        for line in self.process.stdout:
            try:
                msg = json.loads(line)
                if os.environ.get("ROCINEMA_TRACE"):
                    print("RPC received",msg.get("id"),msg.get("method","response"),flush=True)
                self.messages.put(msg)
            except (ValueError, UnicodeDecodeError):
                continue
        self.messages.put(None)

    def send(self, message):
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}).encode() + b"\n")
        self.process.stdin.flush()

    def rpc(self, method, params):
        self.sequence += 1
        label = params.get("name", method)
        if self.sequence < 5:
            print(f"Bridge: {label}", flush=True)
        self.send({"id": self.sequence, "method": method, "params": params})
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            try:
                msg = self.messages.get(timeout=max(.01, deadline - time.monotonic()))
            except queue.Empty:
                break
            if msg is None:
                raise RuntimeError("Studio MCP bridge exited")
            if msg.get("id") == self.sequence:
                if "error" in msg:
                    raise RuntimeError(str(msg["error"]))
                return msg["result"]
        raise RuntimeError(f"Timeout waiting for {label}")

    def connect(self):
        self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                "clientInfo": {"name": "RoCinema", "version": "1"}})
        self.send({"method": "notifications/initialized"})
        advertised = self.rpc("tools/list", {})["tools"]
        require(any(tool["name"]=="screen_capture" for tool in advertised), "Viewport capture is unavailable")

    def tool(self, name, **args):
        result = self.rpc("tools/call", {"name": name, "arguments": args})
        if result.get("isError"):
            raise RuntimeError(str(result.get("content"))[:650])
        return result["content"][0]

    def close(self):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.terminate()


def select_studio(studio):
    for attempt in range(20):
        result = studio.tool("list_roblox_studios")
        places = json.loads(result["text"])["studios"]
        matches = [p for p in places if p.get("persistedToCloud") is False
                   and PureWindowsPath(p.get("file") or "").name == "LastCrossing.rbxl"]
        if matches:
            require(len(matches) == 1 and matches[0].get("mode") == "Edit",
                    "Open exactly one local LastCrossing.rbxl in Edit mode")
            return matches[0]["id"]
        time.sleep(1)
    raise ValueError("No local LastCrossing.rbxl is ready in Studio")



def capture(studio, dest, f):
    sid = select_studio(studio)
    def lua(code, model="Client"):
        return studio.tool("execute_luau", studio_id=sid, datamodel_type=model, code=code)["text"]
    # Compare the actual loaded modules with disk before playing or reusing any frames.
    modules = [("game.ReplicatedStorage.RoCinemaScene", ROOT/"src/Scene.luau"),
               ("game.StarterPlayer.StarterPlayerScripts.Projector", ROOT/"src/Projector.client.luau")]
    digest = hashlib.sha256((ROOT/"LastCrossing.rbxl").read_bytes())
    for instance, path in modules:
        # A compact equality check keeps long multiline RPC payloads off the Wine bridge.
        source = path.read_text().rstrip()
        digest.update(source.encode())
        value = 0
        for byte in source.encode():
            value = (31 * value + byte) % 2**32
        code = (f'assert(game.PlaceId==0); local s={instance}.Source:gsub("%s+$","");'
                'local h=0;for i=1,#s do h=(31*h+s:byte(i))%4294967296 end;'
                'return tostring(#s).."|"..tostring(h)')
        require(lua(code,"Edit") == f"{len(source.encode())}|{value}", "Rebuild and reopen the local place")
    spec = lua('return game:GetService("HttpService"):JSONEncode(require(game.ReplicatedStorage.Film))', "Edit")
    require(json.loads(spec) == f, "The open place has a different film spec")
    played = False
    simulate = False
    try:
        studio.tool("start_stop_play", studio_id=sid, is_start=True)
        played = True
        ready = lua('local s=workspace:WaitForChild("RoCinemaStage",25); assert(s and s:WaitForChild("SeekFrame",5),"Scene failed to load");return "ready"')
        require("ready" in ready, "Projector was not ready")
        sim = 'local s=game:GetService("StudioDeviceSimulatorService");'
        previous = lua(sim+'return s:GetDeviceAsync()')
        if previous == "default":
            simulate = True
            lua(sim+'for _,id in s:GetDeviceListAsync() do if id=="hd_720" then s:GetDeviceInfoAsync(id);s:SetDeviceAsync(id);break end end;task.wait(.4);return s:GetDeviceAsync()')
        geometry = lua('return tostring(workspace.CurrentCamera.ViewportSize).."|"..version()')
        digest.update(geometry.encode())
        digest.update(json.dumps(f, sort_keys=True).encode())
        frame_dir = CACHE / ("take-" + digest.hexdigest()[:20])
        frame_dir.mkdir(parents=True, exist_ok=True)
        total = round(f["fps"] * f["duration"])
        for i in range(total):
            path = frame_dir / f"frame-{i:05}.jpg"
            if not path.exists():
                response = lua(f'return workspace.RoCinemaStage.SeekFrame:Invoke({i})')
                require(response.strip() == str(i), f"Frame {i} was not acknowledged: {response[:200]}")
                block = studio.tool("screen_capture", studio_id=sid, capture_id=f"RoCinema_{i:05}")
                require(block["type"] == "image", "Studio did not return a viewport image")
                jpg = base64.b64decode(block["data"], validate=True)
                require(jpg.startswith(b"\xff\xd8") and jpg.endswith(b"\xff\xd9"), "Incomplete Studio JPEG")
                temp = path.with_suffix(".partial")
                temp.write_bytes(jpg)
                temp.replace(path)
            if i % f["fps"] == 0:
                print(f"Studio frames {i+1}/{total}", flush=True)
    finally:
        if played:
            try:
                if simulate:
                    lua('game:GetService("StudioDeviceSimulatorService"):StopSimulationAsync();return "restored"')
            finally:
                studio.tool("start_stop_play", studio_id=sid, is_start=False)
    finish(frame_dir, dest)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    ap.add_argument("--config", type=Path, default=Path(os.environ.get("CODEX_HOME", Path.home()/".codex"))/"config.toml")
    args = ap.parse_args()
    require(args.output.suffix.lower() == ".mp4" and not args.output.exists(), "Choose a fresh MP4 output")
    f = load()
    speech(f)
    lock = (CACHE/"capture.lock").open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise ValueError("Another RoCinema capture is active") from None
    studio = Studio(args.config)
    try:
        studio.connect()
        capture(studio, args.output, f)
    finally:
        studio.close()
        lock.close()


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as err:
        sys.exit(str(err))
