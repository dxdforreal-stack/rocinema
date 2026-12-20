local store=game:GetService("ReplicatedStorage")
local run=game:GetService("RunService")
local player=game:GetService("Players").LocalPlayer
local film=require(store:WaitForChild("Film"))
local stage=Instance.new("Folder")
stage.Name="RoCinemaStage"
local sample=require(store:WaitForChild("RoCinemaStage"))(stage,film)
stage.Parent=workspace
local gui=game:GetService("StarterGui")
task.spawn(function()
    -- CoreScripts can finish initializing after this LocalScript starts.
    for _=1,40 do
        local ok=pcall(function() gui:SetCore("TopbarEnabled",false) end)
        pcall(function() gui:SetCoreGuiEnabled(Enum.CoreGuiType.All,false) end)
        if ok then break end
        task.wait(.1)
    end
end)
game:GetService("UserInputService").MouseIconEnabled=false
local cam=workspace.CurrentCamera
cam.CameraType=Enum.CameraType.Scriptable
-- Full-viewport color slates let the host locate the film gate and its first frame.
local slate=Instance.new("ScreenGui")
slate.Name="FilmGate"
slate.ScreenInsets=Enum.ScreenInsets.None
slate.IgnoreGuiInset=true
slate.DisplayOrder=100
slate.ResetOnSpawn=false
local fill=Instance.new("Frame")
fill.Size=UDim2.fromScale(1,1)
fill.BorderSizePixel=0
fill.BackgroundColor3=Color3.fromRGB(255,0,255)
fill.Parent=slate
slate.Parent=player:WaitForChild("PlayerGui")
local start=nil
local function roll()
    fill.BackgroundColor3=Color3.fromRGB(255,0,255)
    start=os.clock()+0.65
end
game:GetService("UserInputService").InputBegan:Connect(function(input)
    if input.KeyCode==Enum.KeyCode.Space then roll() end
end)
stage:GetAttributeChangedSignal("Roll"):Connect(roll)
local function draw(t)
    local cf,fov,focus=sample(t)
    cam.CFrame=cf
    cam.FieldOfView=fov
    cam.Focus=CFrame.new(focus)
end
-- A capture step holds the scene until the next frame request.
local held=nil
local step=Instance.new("BindableFunction")
step.Name="SeekFrame"
step.OnInvoke=function(frame)
    assert(type(frame)=="number" and frame%1==0 and frame>=0 and frame<film.fps*film.duration)
    slate.Enabled=false
    held=frame/film.fps
    draw(held)
    -- Allow a complete viewport presentation before the screenshot RPC.
    run.RenderStepped:Wait()
    run.RenderStepped:Wait()
    return frame
end
step.Parent=stage
run:BindToRenderStep("RoCinema",Enum.RenderPriority.Camera.Value+1,function()
    if held~=nil then return end
    local t=start and os.clock()-start or -1
    local ended=t>=film.duration+.25
    slate.Enabled=t<0 or ended
    if ended then fill.BackgroundColor3=Color3.fromRGB(0,255,255) end
    draw(math.clamp(t,0,film.duration))
end)
stage:SetAttribute("Ready",true)
