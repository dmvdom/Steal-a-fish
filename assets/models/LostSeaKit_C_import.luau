-- Written by assets/blender/lostsea_import.py. Run in Studio (Edit) after inserting the uploaded
-- LostSeaKit_C.glb as ServerStorage.LostSeaKitImport. Safe to run again: it replaces only its own models.
-- one line per model: name|box min|box max|part=r,g,b,material,transparency,collide(0/1),fidelity,smooth(0/1);...
local MANIFEST = [==[
StormSpire|-8.493,-1.322,-8.800|8.732,38.000,8.813|Rock=72,80,122,Slate,0,1,Default,0;RockLight=124,138,196,Slate,0,0,Box,0;GlowBolt=255,176,14,Neon,0,0,Box,0;GlowSpark=24,104,255,Neon,0,0,Box,0
ThunderArch|-22.730,-2.124,-6.789|22.771,28.619,6.351|Rock=72,80,122,Slate,0,1,PreciseConvexDecomposition,0;RockLight=124,138,196,Slate,0,0,Box,0;Brass=222,164,66,Metal,0,0,Box,0;GlowBolt=255,176,14,Neon,0,0,Box,0;GlowSpark=24,104,255,Neon,0,0,Box,0
TeslaCoral|-5.764,-1.102,-4.808|5.532,20.594,5.062|Rock=72,80,122,Slate,0,0,Box,0;Coral=150,84,214,SmoothPlastic,0,0,Box,1;Copper=214,118,62,Metal,0,0,Box,0;Brass=222,164,66,Metal,0,0,Box,1;GlowTips=24,104,255,Neon,0,0,Box,0;GlowArcs=255,176,14,Neon,0,0,Box,0
LightningRod|-3.409,-1.000,-3.456|3.409,31.000,3.456|Stone=124,138,196,Slate,0,1,Default,0;Brass=222,164,66,Metal,0,1,Default,0;Copper=214,118,62,Metal,0,0,Box,0;Insulators=60,190,190,SmoothPlastic,0,0,Box,0;GlowBall=24,104,255,Neon,0,0,Box,1;GlowBolt=255,176,14,Neon,0,0,Box,0
StormCloud|-13.787,-0.008,-9.089|13.900,10.992,9.294|CloudDark=70,76,118,SmoothPlastic,0,0,Box,1;Cloud=118,128,190,SmoothPlastic,0,0,Box,1;GlowBelly=24,104,255,Neon,0,0,Box,1;GlowBolt=255,176,14,Neon,0,0,Box,0
BoltCrystals|-5.981,-1.351,-5.156|5.538,13.006,5.709|Rock=72,80,122,Slate,0,0,Box,0;GlowCrystal=255,176,14,Neon,0,0,Box,0;Crystal=226,104,22,SmoothPlastic,0,0,Box,0;GlowCrystalBlue=24,104,255,Neon,0,0,Box,0;CrystalBlue=22,52,168,SmoothPlastic,0,0,Box,0
PlasmaOrb|-3.750,-1.000,-3.750|3.750,13.200,3.750|Stone=124,138,196,Slate,0,1,Default,0;Brass=222,164,66,Metal,0,0,Box,0;Copper=214,118,62,Metal,0,0,Box,0;Shell=110,150,255,SmoothPlastic,0.78,0,Box,1;GlowArcs=255,36,170,Neon,0,0,Box,0;GlowCore=24,104,255,Neon,0,0,Box,1
StormBuoy|-6.124,-1.367,-5.098|4.829,20.358,5.127|Hull=236,92,44,Metal,0,1,Default,0;White=232,232,226,Metal,0,0,Box,0;Rust=134,78,58,CorrodedMetal,0,0,Box,0;Frame=238,186,60,Metal,0,0,Box,0;Rock=72,80,122,Slate,0,0,Box,0;GlowLamp=255,40,24,Neon,0,0,Box,0;GlowBolt=255,176,14,Neon,0,0,Box,0
BoltPatch|-10.829,-0.408,-8.515|10.701,0.523,8.495|Burn=20,22,42,Slate,0,0,Box,0;Plates=72,80,122,Slate,0,0,Box,0;GlowBolt=255,176,14,Neon,0,0,Box,0;GlowSpark=24,104,255,Neon,0,0,Box,0
DragonGate|-23.994,-1.000,-7.395|23.994,35.559,7.395|Stone=134,114,138,Slate,0,1,PreciseConvexDecomposition,1;StoneLight=196,172,178,Slate,0,0,Box,0;Obsidian=66,48,84,Basalt,0,1,PreciseConvexDecomposition,0;Gold=255,190,52,Metal,0,0,Box,0;Wings=158,58,62,Slate,0,0,Box,0;GlowEyes=255,140,10,Neon,0,0,Box,0;GlowPearl=255,62,8,Neon,0,0,Box,1
DragonStatue|-11.356,-1.000,-10.167|11.356,37.319,10.167|Jade=74,158,122,Marble,0,1,PreciseConvexDecomposition,1;JadeLight=150,212,160,Marble,0,0,Box,0;Obsidian=66,48,84,Basalt,0,1,PreciseConvexDecomposition,0;Plinth=134,114,138,Slate,0,1,PreciseConvexDecomposition,0;Gold=255,190,52,Metal,0,0,Box,0;Wings=206,92,52,Marble,0,0,Box,0;GlowEyes=255,62,8,Neon,0,0,Box,0
DragonHoard|-14.501,-0.696,-11.733|14.333,11.546,12.125|Gold=240,160,34,Foil,0,1,Default,0;Coins=255,206,72,Metal,0,0,Box,0;Wood=142,74,46,WoodPlanks,0,0,Box,0;Steel=150,162,196,Metal,0,0,Box,0;GlowGems=255,16,60,Neon,0,0,Box,0;GlowGemsTeal=0,220,150,Neon,0,0,Box,0
ObsidianSpire|-8.163,-1.927,-6.822|8.646,36.090,8.082|Obsidian=66,48,84,SmoothPlastic,0,1,Default,0;ObsidianLight=146,106,186,SmoothPlastic,0,0,Box,0;GlowMagma=255,62,8,Neon,0,0,Box,0;GlowHot=255,140,10,Neon,0,0,Box,0;Rock=84,62,74,Basalt,0,0,Box,0
MagmaFall|-13.219,-1.000,-8.585|13.366,32.870,8.857|Rock=92,70,84,Basalt,0,1,PreciseConvexDecomposition,0;RockLight=146,114,126,Basalt,0,0,Box,0;Head=134,114,138,Slate,0,0,Box,1;Horns=232,206,164,SmoothPlastic,0,0,Box,0;GlowLava=255,62,8,Neon,0,0,Box,1;GlowHot=255,140,10,Neon,0,0,Box,0;Crust=46,30,38,Basalt,0,0,Box,0
DragonEggNest|-9.262,-1.123,-8.338|8.602,8.697,8.713|Nest=84,62,74,Basalt,0,0,Box,0;Splinters=128,104,128,Basalt,0,0,Box,0;EggJade=46,176,124,SmoothPlastic,0,0,Box,0;EggViolet=132,70,210,SmoothPlastic,0,0,Box,0;EggPearl=244,222,196,SmoothPlastic,0,0,Box,0;GlowCracks=255,62,8,Neon,0,0,Box,0
ChainPillar|-4.595,-1.000,-4.915|4.543,32.200,4.589|Stone=196,172,178,Slate,0,1,PreciseConvexDecomposition,0;StoneDark=104,84,108,Slate,0,0,Box,0;Chain=58,52,74,Metal,0,0,Box,1;Gold=255,190,52,Metal,0,0,Box,0;GlowMagma=255,62,8,Neon,0,0,Box,0
MagmaCrack|-12.125,-0.300,-7.399|12.175,0.619,7.333|GlowMagma=255,62,8,Neon,0,0,Box,0;GlowHot=255,140,10,Neon,0,0,Box,0;Crust=66,46,56,Basalt,0,0,Box,0;CrustLight=112,82,92,Basalt,0,0,Box,0
BoneGiant|-17.810,-1.324,-8.290|18.287,15.679,8.634|Bone=236,222,190,Limestone,0,1,PreciseConvexDecomposition,1;BoneDark=188,158,126,Limestone,0,0,Box,1;Claws=66,48,84,SmoothPlastic,0,0,Box,0;Gold=255,190,52,Metal,0,0,Box,0;Ash=88,58,62,Sand,0,0,Box,0;GlowEmbers=255,62,8,Neon,0,0,Box,0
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
table.insert(report, ("LostSeaKit_C: %d models built clean, %d in the kit"):format(built, #home(SS, "LostSeaKit"):GetChildren()))
return table.concat(report, "\n")
