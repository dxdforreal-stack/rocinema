return function(stage,film)
    if film.lighting then
        local profile=film.lighting
        local lighting=game:GetService("Lighting")
        lighting.ClockTime=profile.clockTime
        lighting.Brightness=profile.brightness
        lighting.Ambient=Color3.new(unpack(profile.ambient))
        lighting.OutdoorAmbient=Color3.new(unpack(profile.outdoor))
    end
    local function create(name,size,cf,color,shape)
        local p=Instance.new("Part")
        p.Name=name
        p.Size=size
        p.CFrame=cf
        p.Color=Color3.fromHex(color)
        p.Shape=Enum.PartType[shape]
        p.Anchored=true
        p.CanCollide=false
        p.CanTouch=false
        p.CastShadow=false
        p.Material=(name=="Sun" or name=="Signal flash" or name=="Lantern glow") and Enum.Material.Neon or Enum.Material.SmoothPlastic
        if name=="Lantern glow" then
            local light=Instance.new("PointLight")
            light.Brightness=2
            light.Range=12
            light.Color=p.Color
            light.Parent=p
        end
        p.Parent=stage
        return p
    end
    return require(script.Parent:WaitForChild("RoCinemaScene"))({Vector3=Vector3,CFrame=CFrame},film,create,
        function(p,cf) p.CFrame=cf end)
end
