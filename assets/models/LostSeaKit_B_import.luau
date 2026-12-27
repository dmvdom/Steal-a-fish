-- Written by assets/blender/lostsea_import.py. Run in Studio (Edit) after inserting the uploaded
-- LostSeaKit_B.glb as ServerStorage.LostSeaKitImport. Safe to run again: it replaces only its own models.
-- one line per model: name|box min|box max|part=r,g,b,material,transparency,collide(0/1),fidelity,smooth(0/1);...
local MANIFEST = [==[
Temple|-26.662,-1.000,-23.299|27.438,37.181,19.000|Marble=242,236,220,Marble,0,1,PreciseConvexDecomposition,0;Trim=204,192,170,Limestone,0,1,PreciseConvexDecomposition,0;Roof=48,84,168,Slate,0,1,PreciseConvexDecomposition,0;Gold=255,196,60,Foil,0,0,Box,0;Weed=62,134,84,SmoothPlastic,0,0,Box,0;Coral=242,104,104,SmoothPlastic,0,0,Box,0;GlowAltar=255,170,30,Neon,0,0,Box,0
CityGate|-22.675,-1.000,-6.471|24.392,32.453,5.000|Marble=242,236,220,Marble,0,1,PreciseConvexDecomposition,0;Trim=204,192,170,Limestone,0,1,PreciseConvexDecomposition,0;Gold=255,196,60,Foil,0,0,Box,0;Lapis=48,84,168,SmoothPlastic,0,0,Box,0;Weed=62,134,84,SmoothPlastic,0,0,Box,0;Coral=242,104,104,SmoothPlastic,0,0,Box,0
SeaKingStatue|-8.847,-1.000,-6.566|8.847,40.200,6.566|Marble=242,236,220,Marble,0,1,Default,0;Trim=204,192,170,Limestone,0,1,Default,0;Gold=255,196,60,Foil,0,0,Box,0;Dark=34,54,104,SmoothPlastic,0,0,Box,0;Coral=242,104,104,SmoothPlastic,0,0,Box,0;Weed=62,134,84,SmoothPlastic,0,0,Box,0
Aqueduct|-24.144,-1.000,-4.368|26.112,24.050,4.200|Stone=238,228,204,Limestone,0,1,PreciseConvexDecomposition,0;Trim=196,178,148,Limestone,0,0,Box,0;Gold=255,196,60,Foil,0,0,Box,0;Lapis=48,84,168,SmoothPlastic,0,0,Box,0;Weed=62,134,84,SmoothPlastic,0,0,Box,0;Coral=242,104,104,SmoothPlastic,0,0,Box,0
GoldDome|-11.914,-1.000,-11.717|11.914,18.156,11.717|Gold=255,196,60,Foil,0,1,PreciseConvexDecomposition,0;GoldRibs=206,140,40,Foil,0,0,Box,0;Dark=34,54,104,SmoothPlastic,0,0,Box,0;Marble=242,236,220,Marble,0,1,PreciseConvexDecomposition,0;Sand=214,202,176,Sand,0,0,Box,0;Coral=242,104,104,SmoothPlastic,0,0,Box,0;Weed=62,134,84,SmoothPlastic,0,0,Box,0
Column|-2.698,-1.000,-2.781|2.698,21.900,2.781|Marble=242,236,220,Marble,0,1,Box,0;Trim=204,192,170,Limestone,0,0,Box,0;Gold=255,196,60,Foil,0,0,Box,0;Weed=62,134,84,SmoothPlastic,0,0,Box,0;Coral=242,104,104,SmoothPlastic,0,0,Box,0
BrokenColumn|-2.968,-1.000,-2.996|2.968,11.466,2.996|Marble=242,236,220,Marble,0,1,Box,0;Trim=204,192,170,Limestone,0,0,Box,0;Gold=255,196,60,Foil,0,0,Box,0;Coral=242,104,104,SmoothPlastic,0,0,Box,0;Weed=62,134,84,SmoothPlastic,0,0,Box,0
FallenColumn|-11.233,-0.909,-3.349|11.233,5.292,3.349|Marble=242,236,220,Marble,0,1,Default,0;Trim=204,192,170,Limestone,0,0,Box,0;Gold=255,196,60,Foil,0,0,Box,0;Coral=242,104,104,SmoothPlastic,0,0,Box,0;Weed=62,134,84,SmoothPlastic,0,0,Box,0
RuneObelisk|-2.643,-1.000,-2.703|2.643,19.100,2.703|Lapis=34,54,104,Slate,0,1,Box,0;Marble=242,236,220,Marble,0,0,Box,0;Gold=255,196,60,Foil,0,0,Box,0;GlowRunes=255,170,30,Neon,0,0,Box,0;Coral=242,104,104,SmoothPlastic,0,0,Box,0;Weed=62,134,84,SmoothPlastic,0,0,Box,0
Mosaic|-11.958,-0.700,-12.037|11.958,0.811,12.037|Base=150,140,124,Limestone,0,0,Box,0;TilesWhite=242,236,220,Marble,0,0,Box,0;TilesLapis=48,84,168,SmoothPlastic,0,0,Box,0;TilesTurquoise=36,168,160,SmoothPlastic,0,0,Box,0;TilesGold=255,196,60,Foil,0,0,Box,0;TilesCoral=244,116,92,SmoothPlastic,0,0,Box,0
Amphoras|-3.706,-0.587,-3.059|3.706,4.971,3.059|Clay=206,110,72,SmoothPlastic,0,0,Box,0;Paint=34,54,104,SmoothPlastic,0,0,Box,0;Coins=255,196,60,Foil,0,0,Box,0;Weed=62,134,84,SmoothPlastic,0,0,Box,0
GhostShip|-33.029,-1.000,-11.009|33.029,47.525,11.009|Hull=124,108,92,WoodPlanks,0,1,PreciseConvexDecomposition,0;HullDark=62,54,56,Wood,0,0,Box,0;Timber=158,140,116,Wood,0,0,Box,0;Sails=196,206,190,Fabric,0,0,Box,0;Trim=164,132,66,CorrodedMetal,0,0,Box,0;Weed=74,122,78,SmoothPlastic,0,0,Box,0;GlowWindows=40,255,120,Neon,0,0,Box,0
LeaningLighthouse|-9.258,-1.000,-10.030|9.258,44.977,10.030|Wall=206,210,196,Concrete,0,1,Default,0;Bands=164,74,62,Concrete,0,1,Default,0;Rock=92,102,106,Rock,0,1,Default,0;Dark=30,34,40,SmoothPlastic,0,0,Box,0;Iron=74,78,88,Metal,0,0,Box,0;Weed=74,122,78,SmoothPlastic,0,0,Box,0;GlowLamp=40,255,120,Neon,0,0,Box,0
SkullRock|-13.721,-1.000,-13.841|13.721,25.983,13.841|Rock=170,178,160,Rock,0,1,PreciseConvexDecomposition,0;Hollow=30,38,38,Rock,0,0,Box,0;Teeth=214,214,186,Limestone,0,0,Box,0;RockDark=92,102,106,Rock,0,1,PreciseConvexDecomposition,0;Moss=74,122,78,Grass,0,0,Box,0;GlowEyes=40,255,120,Neon,0,0,Box,0
GiantAnchor|-7.792,-1.000,-3.362|7.792,21.678,3.362|Rust=150,82,52,CorrodedMetal,0,1,PreciseConvexDecomposition,0;Iron=74,78,88,Metal,0,0,Box,0;Stock=124,108,92,Wood,0,0,Box,0;Barnacles=206,204,180,Limestone,0,0,Box,0;Weed=74,122,78,SmoothPlastic,0,0,Box,0;Rock=92,102,106,Rock,0,0,Box,0
ChainArch|-19.297,-1.000,-3.963|18.901,21.030,2.849|Timber=124,108,92,Wood,0,1,PreciseConvexDecomposition,0;TimberDark=62,54,56,Wood,0,0,Box,0;Stone=148,158,156,Rock,0,1,PreciseConvexDecomposition,0;Iron=74,78,88,Metal,0,0,Box,0;Rust=150,82,52,CorrodedMetal,0,0,Box,0;Weed=74,122,78,SmoothPlastic,0,0,Box,0;GlowLanterns=40,255,120,Neon,0,0,Box,0
BrokenPier|-16.401,-1.000,-6.671|16.401,12.664,6.671|Piles=98,88,84,Wood,0,1,PreciseConvexDecomposition,0;Planks=124,108,92,WoodPlanks,0,1,PreciseConvexDecomposition,0;PlanksPale=158,140,116,WoodPlanks,0,0,Box,0;Rope=186,164,118,Fabric,0,0,Box,0;Iron=74,78,88,Metal,0,0,Box,0;Bone=222,226,204,SmoothPlastic,0,0,Box,0;Weed=74,122,78,SmoothPlastic,0,0,Box,0
Gravestones|-6.204,-1.000,-3.198|6.204,5.709,3.198|Stone=148,158,156,Rock,0,0,Box,0;StonePale=176,184,176,Rock,0,0,Box,0;Carving=48,56,60,Rock,0,0,Box,0;Dirt=80,72,62,Ground,0,0,Box,0;Moss=74,122,78,SmoothPlastic,0,0,Box,0;GlowCandles=40,255,120,Neon,0,0,Box,0
GhostLantern|-2.221,-1.000,-1.666|2.221,13.703,1.666|Post=124,108,92,Wood,0,1,Box,0;Iron=74,78,88,Metal,0,0,Box,0;GlowLantern=40,255,120,Neon,0,0,Box,0;Face=16,44,32,SmoothPlastic,0,0,Box,0;Rock=92,102,106,Rock,0,0,Box,0;Weed=74,122,78,SmoothPlastic,0,0,Box,0
DeadCoral|-7.666,-1.000,-6.580|7.666,17.431,6.580|Branches=52,44,60,Rock,0,0,Box,0;Rock=92,102,106,Rock,0,0,Box,0;GlowTips=40,255,120,Neon,0,0,Box,0;Weed=96,116,92,Fabric,0,0,Box,0
CannonPile|-4.479,-0.281,-4.343|4.479,4.063,4.343|Iron=88,94,106,Metal,0,0,Box,0;Rust=150,82,52,CorrodedMetal,0,0,Box,0;Carriage=124,108,92,WoodPlanks,0,0,Box,0;Dark=22,24,30,SmoothPlastic,0,0,Box,0;Weed=74,122,78,SmoothPlastic,0,0,Box,0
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
table.insert(report, ("LostSeaKit_B: %d models built clean, %d in the kit"):format(built, #home(SS, "LostSeaKit"):GetChildren()))
return table.concat(report, "\n")
