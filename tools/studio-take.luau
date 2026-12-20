-- Executed by Studio's documented RunScript task in the generated local place.
assert(game.PlaceId==0, "Capture requires a local unpublished place")
local store=game:GetService("ReplicatedStorage")
local film=require(store.Film)
local stage=Instance.new("Folder")
stage.Name="RoCinemaStage"
stage.Parent=workspace
local sample=require(store.RoCinemaStage)(stage,film)
local camera=workspace.CurrentCamera
camera.CameraType=Enum.CameraType.Scriptable
local gate=Instance.new("Part")
gate.Name="RoCinemaSlate"
gate.Anchored=true
gate.CanCollide=false
gate.CastShadow=false
gate.Material=Enum.Material.Neon
gate.Size=Vector3.new(200,200,.06)
gate.Color=Color3.fromRGB(255,0,255)
gate.Parent=stage
local function draw(t,slate)
    local cf,fov,focus=sample(t)
    camera.CFrame=cf
    camera.FieldOfView=fov
    camera.Focus=CFrame.new(focus)
    gate.CFrame=slate and cf*CFrame.new(0,0,-2) or CFrame.new(0,-500,0)
end
draw(0,true)
task.wait(12)
local start=os.clock()
repeat
    local t=os.clock()-start
    draw(math.min(t,film.duration),false)
    task.wait()
until os.clock()-start>=film.duration+.25
gate.Color=Color3.fromRGB(0,255,255)
draw(film.duration,true)
task.wait(5)
