-- Written by assets/blender/lostsea_import.py. Run in Studio (Edit) after inserting the uploaded
-- LostSeaKit_A.glb as ServerStorage.LostSeaKitImport. Safe to run again: it replaces only its own models.
-- one line per model: name|box min|box max|part=r,g,b,material,transparency,collide(0/1),fidelity,smooth(0/1);...
local MANIFEST = [==[
DragonRibs|-23.739,-1.504,-37.488|23.744,37.044,35.744|RibsLeft=234,220,186,Limestone,0,1,PreciseConvexDecomposition,0;RibsRight=234,220,186,Limestone,0,1,PreciseConvexDecomposition,0;Spine=234,220,186,Limestone,0,0,Box,0;BoneDark=150,126,96,Limestone,0,0,Box,0;Moss=112,156,54,Grass,0,0,Box,0;Vines=58,116,52,SmoothPlastic,0,0,Box,0;Blooms=255,104,72,SmoothPlastic,0,0,Box,0
DragonSkull|-18.203,-1.979,-23.642|18.203,30.800,25.000|Bone=234,220,186,Limestone,0,1,PreciseConvexDecomposition,0;Jaw=234,220,186,Limestone,0,1,PreciseConvexDecomposition,0;Horns=112,84,66,Slate,0,0,Box,0;Teeth=255,247,222,SmoothPlastic,0,0,Box,0;GlowEyes=255,140,16,Neon,0,0,Box,0;Moss=112,156,54,Grass,0,0,Box,0;Vines=58,116,52,SmoothPlastic,0,0,Box,0
TikiHead|-5.713,-0.941,-5.096|5.713,18.300,5.197|Stone=128,130,122,Slate,0,1,Default,0;StoneDark=78,80,80,Slate,0,0,Box,0;StoneLight=176,174,156,Slate,0,0,Box,0;GlowEyes=255,140,16,Neon,0,0,Box,0;Moss=112,156,54,Grass,0,0,Box,0;Vines=58,116,52,SmoothPlastic,0,0,Box,0
RuinGate|-12.535,-1.247,-3.856|12.535,23.800,4.076|Stone=128,130,122,Slate,0,1,PreciseConvexDecomposition,0;StoneDark=78,80,80,Slate,0,0,Box,0;StoneLight=176,174,156,Slate,0,0,Box,0;GlowRunes=255,140,16,Neon,0,0,Box,0;Moss=112,156,54,Grass,0,0,Box,0;Vines=58,116,52,SmoothPlastic,0,0,Box,0
JungleFall|-32.214,-1.133,-9.352|32.259,37.000,9.092|Cliff=66,58,66,Slate,0,1,PreciseConvexDecomposition,0;Carving=128,130,122,Slate,0,0,Box,0;GlowEyes=255,140,16,Neon,0,0,Box,0;Water=70,196,214,SmoothPlastic,0.18,0,Box,0;Foam=238,252,250,SmoothPlastic,0,0,Box,0;Moss=112,156,54,Grass,0,0,Box,0;Ferns=74,150,62,SmoothPlastic,0,0,Box,0
TreeFern|-7.503,-1.127,-7.343|7.820,24.108,7.828|Trunk=104,72,50,Wood,0,1,Hull,0;Fronds=74,150,62,SmoothPlastic,0,0,Box,0;FrondsYoung=150,204,76,SmoothPlastic,0,0,Box,0;DeadFronds=166,118,62,SmoothPlastic,0,0,Box,0
FernBush|-4.983,-0.669,-5.311|5.278,5.640,4.997|Fronds=74,150,62,SmoothPlastic,0,0,Box,0;FrondsYoung=150,204,76,SmoothPlastic,0,0,Box,0;Base=104,72,50,Grass,0,0,Box,0
AmberCluster|-4.340,-1.206,-3.896|4.170,8.197,3.903|Rock=66,58,66,Slate,0,0,Box,0;Amber=255,158,36,SmoothPlastic,0.28,0,Box,0;GlowAmber=255,140,16,Neon,0,0,Box,0
StoneTorch|-1.584,-0.883,-1.533|1.488,8.900,1.563|Stone=128,130,122,Slate,0,1,Box,0;StoneLight=176,174,156,Slate,0,0,Box,0;GlowFlame=255,96,12,Neon,0,0,Box,0;GlowFlameCore=255,176,24,Neon,0,0,Box,0;Moss=112,156,54,Grass,0,0,Box,0
ExplorerCamp|-11.484,-0.807,-6.944|12.249,11.204,8.900|Canvas=236,214,164,Fabric,0,1,PreciseConvexDecomposition,0;Red=206,62,52,Fabric,0,0,Box,0;Wood=158,108,66,Wood,0,0,Box,0;WoodDark=98,64,42,Wood,0,0,Box,0;Brass=255,190,60,Metal,0,0,Box,0;Map=255,236,188,SmoothPlastic,0,0,Box,0;GlowLantern=255,140,16,Neon,0,0,Box,0
AmmoniteFossil|-7.209,-1.094,-3.301|7.181,14.069,2.540|Slab=182,146,100,Sandstone,0,1,Hull,0;SlabDark=128,98,70,Sandstone,0,0,Box,0;Shell=222,112,44,SmoothPlastic,0,0,Box,0;ShellInner=38,142,128,SmoothPlastic,0,0,Box,0;Ribs=255,186,98,SmoothPlastic,0,0,Box,0;Moss=112,156,54,Grass,0,0,Box,0
SeaDinoSkeleton|-21.133,-0.860,-9.569|21.427,14.303,10.026|Bone=234,220,186,Limestone,0,1,PreciseConvexDecomposition,0;BoneDark=150,126,96,Limestone,0,0,Box,0;Teeth=255,247,222,SmoothPlastic,0,0,Box,0;Sand=196,160,104,Sand,0,0,Box,0;Ferns=74,150,62,SmoothPlastic,0,0,Box,0;GlowAmber=255,140,16,Neon,0,0,Box,0
AmberPillar|-4.286,-1.359,-4.344|4.238,15.950,4.251|Rock=128,98,70,Sandstone,0,1,Hull,0;Amber=255,158,36,SmoothPlastic,0.5,1,Hull,0;GlowCore=255,140,16,Neon,0,0,Box,0;Bug=58,34,26,SmoothPlastic,0,0,Box,0;Wings=120,58,22,SmoothPlastic,0,0,Box,0;Moss=112,156,54,Grass,0,0,Box,0
Horsetail|-4.337,-0.819,-4.065|4.147,17.900,3.570|Stems=86,150,74,SmoothPlastic,0,0,Box,0;Bands=70,52,44,SmoothPlastic,0,0,Box,0;Needles=148,206,84,SmoothPlastic,0,0,Box,0;Cones=226,132,56,SmoothPlastic,0,0,Box,0
DinoNest|-7.553,-0.800,-7.394|7.083,5.993,7.243|Nest=120,86,56,Mud,0,1,Default,0;Twigs=176,128,78,Wood,0,0,Box,0;Eggs=252,240,212,SmoothPlastic,0,0,Box,0;Spots=40,158,150,SmoothPlastic,0,0,Box,0;Ferns=74,150,62,SmoothPlastic,0,0,Box,0;Baby=126,200,74,SmoothPlastic,0,0,Box,0;Dark=44,34,34,SmoothPlastic,0,0,Box,0
Iceberg|-22.376,-1.000,-15.019|22.132,47.297,17.824|Ice=138,208,242,Ice,0,1,Default,0;IceDeep=44,128,200,Ice,0,0,Box,0;Snow=246,251,255,Snow,0,0,Box,0;GlowIce=30,200,255,Neon,0,0,Box,0
IceArch|-21.189,-1.807,-6.891|21.257,26.801,6.174|IceLeft=138,208,242,Ice,0,1,PreciseConvexDecomposition,0;IceRight=138,208,242,Ice,0,1,PreciseConvexDecomposition,0;IceDeep=44,128,200,Ice,0,0,Box,0;Snow=246,251,255,Snow,0,0,Box,0
IceSpikes|-7.587,-1.524,-6.057|7.157,13.685,6.534|Ice=138,208,242,Ice,0,1,Default,0;IceDeep=44,128,200,Ice,0,0,Box,0;GlowIce=30,200,255,Neon,0,0,Box,0;Snow=246,251,255,Snow,0,0,Box,0
FrozenShip|-17.900,-1.000,-10.310|21.857,26.602,9.947|Hull=112,70,48,WoodPlanks,0,1,PreciseConvexDecomposition,0;Trim=196,66,56,Wood,0,0,Box,0;Gold=255,190,60,Metal,0,0,Box,0;Sail=232,226,208,Fabric,0,0,Box,0;Ice=138,208,242,SmoothPlastic,0.22,1,PreciseConvexDecomposition,0;Snow=246,251,255,Snow,0,0,Box,0;GlowLantern=255,140,16,Neon,0,0,Box,0
SnowMound|-9.914,-0.767,-9.455|10.648,4.675,9.118|Snow=246,251,255,Snow,0,1,Default,0;SnowBlue=190,224,246,Snow,0,0,Box,0;Ice=138,208,242,Ice,0,0,Box,0
]==]
local SS = game:GetService("ServerStorage")
local src = SS:FindFirstChild("LostSeaKitImport")
assert(src, "LostSeaKitImport missing")
local function home(parent, name)
	local f = parent:FindFirstChild(name)
	if f and f:GetAttribute("StandIn") then -- plain test blocks: they go
		f:Destroy()
		f = nil
	end
	if not f then
		f = Instance.new("Folder")
		f.Name = name
		f.Parent = parent
	end
	return f
end
local RS = game:GetService("ReplicatedStorage")
local function folderOf(name)
	if name:match("^Sky") then
		return home(RS, "LostSky")
	elseif name:match("^Vortex") or name:match("^RuneRing") or name:match("^RuneStone") or name:match("^FloatRock") then
		return home(RS, "LostPortal")
	end
	return home(SS, "LostSeaKit")
end
local meshes = {}
for _, d in src:GetDescendants() do
	if d:IsA("MeshPart") then
		local model, part = d.Name:match("^(.-)__(.+)$")
		if model then
			meshes[model] = meshes[model] or {}
			meshes[model][part] = d
		end
	end
end
local FLIP = CFrame.Angles(0, math.pi, 0) -- the importer hands meshes over turned half round
local report, built = {}, 0
local function v3(s)
	local t = s:split(",")
	return Vector3.new(tonumber(t[1]), tonumber(t[2]), tonumber(t[3]))
end
for line in MANIFEST:gmatch("[^\n]+") do
	local name, lo, hi, list = line:match("^(.-)|(.-)|(.-)|(.+)$")
	local found = meshes[name]
	if not found then
		table.insert(report, "MISSING " .. name)
		continue
	end
	local lowest, highest = v3(lo), v3(hi)
	local tpl = Instance.new("Model")
	tpl.Name = name
	local ref, bad = nil, 0
	for item in list:gmatch("[^;]+") do
		local part, spec = item:match("^(.-)=(.+)$")
		local s = spec:split(",")
		local p = found[part]
		if not p then
			table.insert(report, "NO PART " .. name .. "." .. part)
			bad += 1
			continue
		end
		ref = ref or p.CFrame
		local np = p:Clone()
		for _, c in np:GetChildren() do
			c:Destroy()
		end
		np.Name = part
		np.CFrame = FLIP * ref:ToObjectSpace(p.CFrame)
		np.Color = Color3.fromRGB(tonumber(s[1]), tonumber(s[2]), tonumber(s[3]))
		np.Material = (Enum.Material :: any)[s[4]]
		np.Transparency = tonumber(s[5])
		np.CastShadow = np.Transparency == 0 and np.Material ~= Enum.Material.Neon
		np.Anchored = true
		np.CanTouch = false
		np.CanCollide = s[6] == "1"
		np.CanQuery = np.CanCollide
		pcall(function()
			np.CollisionFidelity = if np.CanCollide then (Enum.CollisionFidelity :: any)[s[7]] else Enum.CollisionFidelity.Box
		end)
		np.Parent = tpl
	end
	-- the pivot goes back to the middle of the floor
	local mn, mx = Vector3.one * math.huge, -Vector3.one * math.huge
	for _, p in tpl:GetChildren() do
		local h = p.Size / 2
		for k = 0, 7 do
			local c = p.CFrame:PointToWorldSpace(Vector3.new(if k % 2 == 0 then h.X else -h.X, if k // 2 % 2 == 0 then h.Y else -h.Y, if k // 4 == 0 then h.Z else -h.Z))
			mn, mx = mn:Min(c), mx:Max(c)
		end
	end
	for _, p in tpl:GetChildren() do
		p.CFrame = p.CFrame - (mn - lowest)
	end
	tpl.WorldPivot = CFrame.new()
	if ((mx - mn) - (highest - lowest)).Magnitude > 0.2 then
		table.insert(report, ("SIZE %s is %s, should be %s"):format(name, tostring(mx - mn), tostring(highest - lowest)))
		bad += 1
	end
	local folder = folderOf(name)
	local was = folder:FindFirstChild(name)
	if was then
		was:Destroy()
	end
	tpl.Parent = folder
	built += if bad == 0 then 1 else 0
end
src:Destroy()
table.insert(report, ("LostSeaKit_A: %d models built clean, %d in the kit"):format(built, #home(SS, "LostSeaKit"):GetChildren()))
return table.concat(report, "\n")
