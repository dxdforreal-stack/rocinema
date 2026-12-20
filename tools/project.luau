-- Offline storyboard projection of the same sampled Part geometry used by Studio.
local fs=require("@lune/fs")
local serde=require("@lune/serde")
local rb=require("@lune/roblox")
local process=require("@lune/process")
local film=serde.decode("json",fs.readFile(process.args[2] or "film.json"))
local out=process.args[1]
local V=rb.Vector3
local parts={}
local layers={Sky=0,Haze=1,Sun=2,Water=3,Reflection=4,["Far quay"]=5,["Wharf plank"]=6}
local function create(name,size,cf,hex,shape)
    local obj={size=size,cf=cf,shape=shape,hex=hex,layer=layers[name] or 7}
    table.insert(parts,obj)
    return obj
end
local sample=require("../src/Scene")(rb,film,create,function(obj,cf) obj.cf=cf end)
local faces={
    {{1,2,3,4},V.new(0,0,-1)},{{5,8,7,6},V.new(0,0,1)},
    {{1,5,6,2},V.new(0,-1,0)},{{4,3,7,8},V.new(0,1,0)},
    {{1,4,8,5},V.new(-1,0,0)},{{2,6,7,3},V.new(1,0,0)}
}
local signs={{-1,-1,-1},{1,-1,-1},{1,1,-1},{-1,1,-1},
             {-1,-1,1},{1,-1,1},{1,1,1},{-1,1,1}}
local key=V.new(-.5,.72,.95).Unit
local function shade(hex,light)
    local result=0
    for i=1,5,2 do
        result=result*256+math.clamp(math.round(tonumber(hex:sub(i,i+1),16)*light),0,255)
    end
    return result
end
local W,H=1280,720
local function project(frame)
    local camera,fov=sample(frame/film.fps)
    local focal=H*.5/math.tan(math.rad(fov*.5))
    local surfaces={}
    local function screen(point)
        return math.round(W/2-focal*point.X/point.Z),math.round(H/2+focal*point.Y/point.Z)
    end
    for index,p in parts do
        local transform=camera:ToObjectSpace(p.cf)
        local half=p.size*.5
        if p.shape=="Ball" then
            local center=transform.Position
            if center.Z<-.1 then
                local x,y=screen(center)
                local r=focal*half.X/-center.Z
                table.insert(surfaces,{p.layer,-center.Z,index,shade(p.hex,1),{x-r,y-r,x+r,y+r}})
            end
        else
            local pts={}
            for i,s in signs do pts[i]=transform*V.new(s[1]*half.X,s[2]*half.Y,s[3]*half.Z) end
            for fi,face in faces do
                local normal=transform:VectorToWorldSpace(face[2])
                local ids=face[1]
                if normal:Dot(pts[ids[1]])>=0 then continue end
                local coords={}
                local prev=pts[ids[4]]
                local depth=0
                for _,id in ids do
                    local v=pts[id]
                    if (v.Z<-.1)~=(prev.Z<-.1) then
                        local cut=prev:Lerp(v,(-.1-prev.Z)/(v.Z-prev.Z))
                        local x,y=screen(cut)
                        table.insert(coords,x);table.insert(coords,y)
                    end
                    if v.Z<-.1 then
                        local x,y=screen(v)
                        table.insert(coords,x);table.insert(coords,y)
                    end
                    depth-=v.Z/4
                    prev=v
                end
                if #coords>=6 then
                    local light=.82+.23*math.max(0,p.cf:VectorToWorldSpace(face[2]):Dot(key))
                    table.insert(surfaces,{p.layer,depth,index*6+fi,shade(p.hex,light),coords})
                end
            end
        end
    end
    table.sort(surfaces,function(a,b)
        if a[1]~=b[1] then return a[1]<b[1] end
        if a[2]~=b[2] then return a[2]>b[2] end
        return a[3]<b[3]
    end)
    local pixels={}
    for i,s in surfaces do pixels[i]={s[4],s[5]} end
    fs.writeFile(string.format("%s/%05d.json",out,frame),serde.encode("json",pixels))
end
for i=0,math.round(film.duration*film.fps)-1 do project(i) end
