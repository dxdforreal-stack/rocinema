-- The same sampler drives Studio and the local frame capture. Distances are studs.
return function(types, film, create, move)
    local V, C = types.Vector3, types.CFrame
    local sin, cos, rad = math.sin, math.cos, math.rad
    local function box(name, size, cf, color, shape)
        return create(name, V.new(unpack(size)), cf, color, shape or "Block")
    end
    local function block(name, x,y,z, w,h,d, color)
        return box(name,{w,h,d}, C.new(x,y,z),color)
    end
    -- Painted horizon, warm disk, and layered marine haze.
    local palette=film.lighting and film.lighting.palette
    local blue=palette=="blue"
    local rose=palette=="rose"
    local sky = blue and {"35456c","3c5277","465c81","526e91","627e9c","748da8"}
        or rose and {"a68b9e","bc98a1","d3a4a4","e2afaa","f3c3ae","ffe0b9"}
        or {"e7a38c","edac91","f2b698","f5c1a1","f8caab","fbd2b3"}
    block("Sky",0,38,-95,600,175,1,blue and "2d375a" or rose and "947e99" or "da958c")
    for i,color in sky do
        block("Haze",0,22-(i-1)*5,-92,600,5.04,1,color)
    end
    box("Sun",{9,9,9},C.new(-24,10,-78),blue and "dce8fc" or "ffe3ad","Ball")
    block("Water",0,-1.65,-21,280,1.4,141,blue and "496781" or "719b9b")
    for i=1,48 do
        local x = (i*19 % 79)-39
        local z = -3-(i*7 % 43)
        block("Reflection",x,-0.934,z,1.2+i%6,0.03,0.10+i%3*0.05,
            (i%4==0 and "e8c397") or (i%2==0 and "95b0aa") or "678e93")
    end
    for i=-9,9 do
        local height = 1.2 + (sin(i*1.7)*0.5+0.5)*3.4
        block("Far quay",i*5,height/2-0.8,-55,5.3,height,3,"9b9295")
    end
    -- An open foreground and a rail behind the actors keep the faces readable.
    for i=-15,15 do
        block("Wharf plank",i*0.73,-0.13,0,0.718,0.26,5.4,
            ({"ae8170","bd917b","b78c78"})[1+(i+15)%3])
    end
    for i=-3,3 do
        block("Post",i*3.25,0.01,-2.45,0.24,2.6,0.24,"405c60")
        block("Post cap",i*3.25,1.34,-2.45,0.33,0.12,0.33,"e6b783")
    end
    block("Rail",0,1.02,-2.48,20,0.13,0.14,"657c79")
    block("Low rail",0,0.48,-2.48,20,0.09,0.09,"667878")
    -- Streetlamp silhouette at the outer edge of the wide shot.
    block("Lamp post",-5.3,2.48,-1.95,0.14,5.2,0.14,"344e54")
    block("Lamp arm",-4.97,5,-1.95,0.8,0.12,0.12,"344e54")
    block("Lamp hood",-4.62,4.85,-1.95,0.56,0.24,0.42,"385259")
    block("Lamp glass",-4.62,4.68,-1.95,0.42,0.16,0.3,"ffdaa0")

    if film.environment=="shelter" then
        block("Shelter roof",0,5.48,-1.43,11.7,.32,2.35,"293c54")
        block("Shelter fascia",0,5.15,-.25,11.7,.4,.22,"456279")
        for _,x in {-5.55,5.55} do block("Shelter pillar",x,2.62,-1.86,.27,5.3,.29,"405c70") end
        block("Timber wall",0,.63,-2.53,11.5,1.35,.16,"30475f")
        for _,x in {-3.7,0,3.7} do
            block("Window transom",x,4.11,-2.55,3.55,.12,.12,"527489")
            block("Window sill",x,1.43,-2.44,3.52,.13,.32,"5a7384")
            block("Window stile",x-1.78,2.84,-2.52,.13,2.8,.16,"4a637a")
        end
        block("Bench seat",-1.3,.72,-1.06,2.4,.15,1.05,"b18f75")
        block("Bench back",-1.3,1.24,-1.63,2.4,.37,.16,"996c61")
        for _,x in {-2.23,-.37} do block("Bench leg",x,.36,-1.17,.15,.7,.61,"435268") end
        block("Desk",2.55,.68,-1.65,2.25,1.25,.76,"67566b")
        block("Desk top",2.55,1.35,-1.65,2.34,.14,.85,"b18873")
        block("Desk radio",2.63,1.58,-1.65,.68,.33,.44,"364f64")
        block("Radio dial",2.66,1.61,-1.416,.19,.10,.05,"e7b271")
        block("Lantern base",3.34,1.48,-1.68,.28,.12,.29,"2c3e50")
        block("Lantern glow",3.34,1.72,-1.68,.17,.39,.19,"ffcf83")
        block("Lantern hood",3.34,1.95,-1.68,.29,.10,.3,"2c3e50")
        block("Shelter sign",0,4.70,-.40,2.18,.36,.12,"d4a876")
        for i=-4,4 do
            block("Sign inlay",i*.21,4.70,-.33,.13,.038,.026,"785d69")
        end
    end

    local ferry = {}
    local function boat(n,x,y,z,w,h,d,c)
        local cf=C.new(x,y,z)
        table.insert(ferry,{box(n,{w,h,d},cf,c),cf})
    end
    boat("Keel",0,0.02,0,7.2,0.94,2.6,"304d5e")
    boat("Waterline",0,-0.39,0,7.05,0.17,2.63,"af6557")
    boat("Cabin",0,0.97,0,5.8,1.05,2.15,"eac49c")
    boat("Roof",0,1.59,0,6.18,0.21,2.45,"364f5a")
    for i=-2,2 do boat("Cabin window",i*1.04,1.07,1.08,0.73,0.53,0.05,"50747e") end
    boat("Wheelhouse",1.1,1.97,0,2.08,0.64,1.43,"cf9479")
    boat("Wheelhouse glass",1.1,2.01,0.72,1.6,0.32,0.06,"506776")
    boat("Mast",0.6,2.83,0,0.11,1.35,0.11,"354d55")
    local beacon=box("Signal flash",{0.48,0.48,0.48},C.new(),"ffdf91","Ball")

    local actors = {}
    for _,actor in film.cast do
        local parts={}
        local function piece(joint,n,x,y,z,w,h,d,col)
            local cf=C.new(x,y,z)
            table.insert(parts,{box(n,{w,h,d},cf,col),joint,cf})
        end
        local dark="334450"
        for _,side in {-1,1} do
            if film.environment then
                local leg=side==1 and "right" or "left"
                piece(leg.."Thigh","Trouser",0,-.29,0,.56,.62,.65,dark)
                piece(leg.."Shin","Trouser",0,-.25,0,.53,.55,.61,dark)
                piece(leg.."Shin","Boot",0,-.52,.09,.60,.32,.88,"403e46")
                piece(leg.."Shin","Sole",0,-.625,.09,.62,.12,.90,"c8a680")
            else
                piece("root","Trouser",side*.32,.72,0,.58,1.18,.67,dark)
                piece("root","Boot",side*.32,.17,.09,.60,.32,.88,"403e46")
                piece("root","Sole",side*.32,.065,.09,.62,.12,.90,"c8a680")
            end
            local limb=side==1 and "right" or "left"
            piece(limb,"Sleeve",0,-.44,0,.44,.9,.70,actor.coat)
            piece(limb,"Cuff",0,-.88,0,.45,.16,.71,dark)
            piece(limb,"Hand",0,-1.10,.015,.39,.33,.57,actor.skin)
        end
        piece("root","Jacket",0,1.93,0,1.20,1.37,.79,actor.coat)
        piece("root","Seam",0,1.92,.402,.046,1.29,.027,"735f57")
        piece("root","Hem",0,1.31,0,1.21,.14,.80,dark)
        piece("root","Collar",0,2.53,.045,.94,.21,.76,"e5cfad")
        piece("root","Chest pocket",.34,2.05,.412,.30,.25,.035,"f2d2a1")
        piece("head","Face",0,.50,.015,1.02,.91,.88,actor.skin)
        piece("head","Nose",0,.45,.487,.16,.14,.12,actor.skin)
        for _,side in {-1,1} do
            piece("head","Eye",side*.225,.59,.466,.088,.098,.035,"35363d")
            piece("head","Brow",side*.225,.71,.464,.17,.043,.037,actor.hat)
            piece("head","Ear",side*.53,.47,.01,.13,.24,.30,actor.skin)
        end
        piece(film.environment and "mouth" or "head","Smile",.02,.29,.468,.215,.039,.03,"734a47")
        piece("head","Hair",0,.90,-.035,1.065,.22,.94,actor.hat)
        piece("head","Cap",0,1.08,-.01,1.09,.29,.98,actor.hat)
        piece("head","Cap band",0,.928,.035,1.12,.135,1.02,actor.hat)
        if actor.cap=="visor" or (not actor.cap and actor.id=="Sol") then
            piece("head","Visor",0,.94,.52,1.05,.08,.42,actor.hat)
        else
            piece("head","Hat badge",-.32,.99,.55,.15,.13,.025,"e8bd84")
        end
        table.insert(actors,{actor,parts})
    end

    local function sample(t)
        local worldTime=t+(film.worldOffset or 0)
        local path=C.new(-7.2+(worldTime%29)*.55,.06*sin(worldTime*1.9),-14)
        for _,p in ferry do move(p[1],path*p[2]) end
        local phase=worldTime%3.8
        local on=(phase>0.65 and phase<1.02) or (phase>1.25 and phase<1.64)
        move(beacon,path*C.new(.6,on and 3.52 or -4,0))
        local cue=nil
        for _,window in film.speechCues or {} do
            if t>=window.at and t<window["end"] then
                cue=window
                break
            end
        end
        for _,entry in actors do
            local actor, parts=unpack(entry)
            local roll,right,left,pitch,tilt=0,0,0,0,0
            local sit,mouth=0,0
            if film.environment and cue and cue.who==actor.id then
                mouth=.06*math.max(0,sin((t-cue.at)*29))
            end
            local hasPreset=false
            for _,action in film.actions do
                if action.who==actor.id and t>=action.at and t<action["end"] then
                    hasPreset=true
                    local u=(t-action.at)/(action["end"]-action.at)
                    local w=math.min(1,u*5,(1-u)*5)
                    if action.pose=="point" then right=w*rad(-92); roll=w*rad(26)
                    elseif action.pose=="wave" then roll=w*rad(134+12*sin(u*math.pi*6)); right=w*rad(-17)
                    elseif action.pose=="nod" then pitch=w*rad(11*sin(u*math.pi*4)); left=w*rad(-24)
                    elseif action.pose=="listen" then tilt=w*rad(-12)
                    elseif action.pose=="sit" then sit=w; right=w*rad(-14); left=w*rad(-14)
                    elseif action.pose=="relief" then pitch=w*rad(-9); right=w*rad(-34); left=w*rad(-28); roll=w*rad(16)
                    elseif action.pose=="worry" then tilt=w*rad(10); pitch=w*rad(10); right=w*rad(-48)
                    end
                end
            end
            if cue and not hasPreset then
                local elapsed=t-cue.at
                local weight=math.min(1,elapsed*5,(cue["end"]-t)*5)
                if cue.who==actor.id then
                    pitch=weight*rad(5*sin(elapsed*8))
                    right=weight*rad(-9-11*sin(elapsed*4)^2)
                else
                    tilt=weight*rad(cue.who==film.cast[1].id and -7 or 7)
                end
            end
            local x,z,yaw=actor.x,actor.z or 0,actor.yaw
            local stride,plant=0,0
            for _,walk in film.moves or {} do
                if walk.who~=actor.id or t<walk.at then continue end
                if t>=walk["end"] then
                    x,z,yaw=walk.to[1],walk.to[2],walk.restYaw
                    continue
                end
                local elapsed=t-walk.at
                local length=walk["end"]-walk.at
                local u=elapsed/length
                local transit=u*u*(3-2*u)
                local p,q,r=walk.from,walk.via,walk.to
                local v=1-transit
                x=v*v*p[1]+2*v*transit*q[1]+transit*transit*r[1]
                z=v*v*p[2]+2*v*transit*q[2]+transit*transit*r[2]
                local envelope=math.min(1,elapsed*4,(length-elapsed)*4)
                local walkYaw=math.atan2(v*(q[1]-p[1])+transit*(r[1]-q[1]),v*(q[2]-p[2])+transit*(r[2]-q[2]))
                local heading=math.atan2(sin(walkYaw-rad(yaw)),cos(walkYaw-rad(yaw)))
                yaw+=math.deg(heading)*envelope
                stride=sin(transit*math.pi*1.6*walk.distance)*envelope
                plant=envelope
                break
            end
            right+=stride*rad(18)
            left-=stride*rad(18)
            local height=.017*(1+sin(t*2+actor.x))-.55*sit+.047*math.abs(stride)
            local root=C.new(x,height,z)*C.Angles(0,rad(yaw),0)
            local joints={root=root,head=root*C.new(0,2.57,0)*C.Angles(pitch,0,tilt),
                right=root*C.new(.87,2.50,0)*C.Angles(right,0,roll),
                left=root*C.new(-.87,2.50,0)*C.Angles(left,0,0)}
            if film.environment then
                joints.mouth=joints.head*C.new(0,-mouth,.01)
                for _,side in {-1,1} do
                    local leg=side==1 and "right" or "left"
                    local swing=stride*side
                    local thigh=root*C.new(side*.32,1.32,0)*C.Angles(rad(swing*29-80*sit),0,0)
                    joints[leg.."Thigh"]=thigh
                    joints[leg.."Shin"]=thigh*C.new(0,-.63,0)*C.Angles(rad(80*sit+14*plant*math.max(0,-swing)),0,0)
                end
            end
            for _,p in parts do move(p[1],joints[p[2]]*p[3]) end
        end
        local index=1
        for i,shot in film.shots do if t>=shot.at then index=i end end
        local shot=film.shots[index]
        local finish=film.shots[index+1] and film.shots[index+1].at or film.duration
        local u=math.clamp((t-shot.at)/(finish-shot.at),0,1)
        u=u*u*(3-2*u)
        local a,b,target=V.new(unpack(shot.from)),V.new(unpack(shot.to)),V.new(unpack(shot.look))
        local eye=a:Lerp(b,u)
        if shot.move=="arc" then
            local p,q=a-target,b-target
            local start,stop=math.atan2(p.X,p.Z),math.atan2(q.X,q.Z)
            local theta=start+math.atan2(sin(stop-start),cos(stop-start))*u
            local r0,r1=V.new(p.X,0,p.Z).Magnitude,V.new(q.X,0,q.Z).Magnitude
            local radius=r0+(r1-r0)*u
            eye=V.new(target.X+radius*sin(theta),eye.Y,target.Z+radius*cos(theta))
        end
        return C.lookAt(eye,target),shot.fov,target
    end
    return sample
end
