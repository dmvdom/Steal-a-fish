-- Written by assets/blender/lostsea_import.py. Run in Studio (Edit) after inserting the uploaded
-- LostSeaKit_P.glb as ServerStorage.LostSeaKitImport. Safe to run again: it replaces only its own models.
-- one line per model: name|box min|box max|part=r,g,b,material,transparency,collide(0/1),fidelity,smooth(0/1);...
local MANIFEST = [==[
MysticGate|-18.410,1.100,-6.553|18.574,38.295,6.189|Stone=74,70,126,Slate,0,1,PreciseConvexDecomposition,1;StoneEdge=142,140,200,Limestone,0,0,Box,1;Gold=255,196,60,Foil,0,0,Box,1;Moss=58,142,118,SmoothPlastic,0,0,Box,0;GlowRunes=20,200,255,Neon,0,0,Box,0;GlowEyes=255,36,190,Neon,0,0,Box,0;GlowHeart=120,226,255,Neon,0,0,Box,0
PortalDais|-19.999,-0.600,-14.999|19.999,1.445,14.999|Stone=74,70,126,Slate,0,1,Default,1;StoneEdge=142,140,200,Limestone,0,1,Default,0;Gold=255,196,60,Foil,0,0,Box,0;GlowCircle=20,200,255,Neon,0,0,Box,0
VortexFunnel|-7.600,-7.600,0.000|7.600,7.600,6.000|GlowDeep=44,10,112,Neon,0,0,Box,0;GlowDeep2=196,24,176,Neon,0,0,Box,0
VortexArms|-7.365,-6.578,-0.400|7.365,6.578,0.400|GlowArms=20,200,255,Neon,0,0,Box,0;Haze=150,84,255,SmoothPlastic,0.45,0,Box,0
VortexStars|-7.000,-7.000,-0.600|7.000,7.000,0.600|GlowStars=255,214,120,Neon,0,0,Box,0;GlowPink=255,96,196,Neon,0,0,Box,0
VortexHeart|-2.300,-2.300,-1.000|2.300,2.300,1.000|GlowCore=255,206,96,Neon,0,0,Box,0;GlowIris=255,36,190,Neon,0,0,Box,0
RuneRingBig|-15.475,-15.500,-0.650|15.475,15.500,0.650|Gold=255,196,60,Foil,0,0,Box,1;GlowSigns=20,200,255,Neon,0,0,Box,0
RuneRingMid|-13.264,-12.752,-0.650|13.264,12.752,0.650|Gold=255,196,60,Foil,0,0,Box,1;GlowSigns=255,36,190,Neon,0,0,Box,0
RuneStone1|-1.700,-2.400,-0.550|1.700,2.400,0.550|Stone=74,70,126,Slate,0,0,Box,0;StoneEdge=142,140,200,Limestone,0,0,Box,0;GlowSign=255,255,255,Neon,0,0,Box,0
RuneStone2|-1.700,-2.400,-0.550|1.700,2.400,0.550|Stone=74,70,126,Slate,0,0,Box,0;StoneEdge=142,140,200,Limestone,0,0,Box,0;GlowSign=255,255,255,Neon,0,0,Box,0
RuneStone3|-1.700,-2.400,-0.550|1.700,2.400,0.550|Stone=74,70,126,Slate,0,0,Box,0;StoneEdge=142,140,200,Limestone,0,0,Box,0;GlowSign=255,255,255,Neon,0,0,Box,0
RuneStone4|-1.700,-2.400,-0.550|1.700,2.400,0.550|Stone=74,70,126,Slate,0,0,Box,0;StoneEdge=142,140,200,Limestone,0,0,Box,0;GlowSign=255,255,255,Neon,0,0,Box,0
RuneStone5|-1.700,-2.400,-0.550|1.700,2.400,0.550|Stone=74,70,126,Slate,0,0,Box,0;StoneEdge=142,140,200,Limestone,0,0,Box,0;GlowSign=255,255,255,Neon,0,0,Box,0
RuneStone6|-1.700,-2.400,-0.550|1.700,2.400,0.550|Stone=74,70,126,Slate,0,0,Box,0;StoneEdge=142,140,200,Limestone,0,0,Box,0;GlowSign=255,255,255,Neon,0,0,Box,0
RuneStone7|-1.700,-2.400,-0.550|1.700,2.400,0.550|Stone=74,70,126,Slate,0,0,Box,0;StoneEdge=142,140,200,Limestone,0,0,Box,0;GlowSign=255,255,255,Neon,0,0,Box,0
RuneStone8|-1.700,-2.400,-0.550|1.700,2.400,0.550|Stone=74,70,126,Slate,0,0,Box,0;StoneEdge=142,140,200,Limestone,0,0,Box,0;GlowSign=255,255,255,Neon,0,0,Box,0
FloatRock1|-3.000,-2.500,-2.500|3.000,2.593,2.500|Stone=74,70,126,Slate,0,0,Box,0;StoneEdge=142,140,200,Limestone,0,0,Box,0;Moss=58,142,118,SmoothPlastic,0,0,Box,0;GlowVein=20,200,255,Neon,0,0,Box,0
FloatRock2|-2.134,-3.000,-2.000|2.000,3.000,2.000|Stone=74,70,126,Slate,0,0,Box,0;StoneEdge=142,140,200,Limestone,0,0,Box,0;Moss=58,142,118,SmoothPlastic,0,0,Box,0;GlowVein=20,200,255,Neon,0,0,Box,0
PortalCrystals|-5.010,-0.818,-4.010|5.011,9.002,3.734|Stone=74,70,126,Slate,0,0,Box,0;GlowCrystal=20,200,255,Neon,0,0,Box,0;GlowCrystal2=255,36,190,Neon,0,0,Box,0;CrystalShell=196,214,255,SmoothPlastic,0.66,0,Box,0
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
table.insert(report, ("LostSeaKit_P: %d models built clean, %d in the kit"):format(built, #home(SS, "LostSeaKit"):GetChildren()))
return table.concat(report, "\n")
