-- Written by assets/blender/lostsea_import.py. Run in Studio (Edit) after inserting the uploaded
-- LostSeaKit_D.glb as ServerStorage.LostSeaKitImport. Safe to run again: it replaces only its own models.
-- one line per model: name|box min|box max|part=r,g,b,material,transparency,collide(0/1),fidelity,smooth(0/1);...
local MANIFEST = [==[
CrashedSaucer|-22.702,-1.000,-24.932|22.788,23.590,22.276|GlowLights=104,240,16,Neon,0,0,Box,0;GlowPink=255,34,156,Neon,0,0,Box,0;Hull=206,210,232,SmoothPlastic,0,1,PreciseConvexDecomposition,0;HullDark=56,50,88,SmoothPlastic,0,0,Box,0;AlienGreen=128,216,74,SmoothPlastic,0,0,Box,0;Dome=150,236,255,SmoothPlastic,0.76,0,Box,1;Sand=112,98,146,Sand,0,0,Box,0
StarFreighter|-37.889,-1.000,-16.060|35.755,35.331,15.988|GlowEngines=255,34,156,Neon,0,0,Box,0;GlowWindows=104,240,16,Neon,0,0,Box,0;Hull=240,238,244,SmoothPlastic,0,1,PreciseConvexDecomposition,0;HullDark=56,50,88,SmoothPlastic,0,1,PreciseConvexDecomposition,0;Stripe=255,104,62,SmoothPlastic,0,0,Box,0;Cargo=54,178,176,SmoothPlastic,0,0,Box,0;Sand=112,98,146,Sand,0,0,Box,0
EngineRing|-24.138,-1.000,-8.044|24.138,37.042,7.511|GlowRing=104,240,16,Neon,0,0,Box,0;GlowJets=255,34,156,Neon,0,0,Box,0;Paint=255,190,54,SmoothPlastic,0,1,PreciseConvexDecomposition,0;Panel=240,238,244,SmoothPlastic,0,0,Box,0;Frame=56,50,88,SmoothPlastic,0,1,PreciseConvexDecomposition,0;Metal=150,152,186,SmoothPlastic,0,0,Box,0;Sand=112,98,146,Sand,0,0,Box,0
RobotHead|-11.397,-1.000,-9.191|11.654,23.687,10.012|GlowEye=10,178,255,Neon,0,0,Box,0;GlowBulb=104,240,16,Neon,0,0,Box,0;Shell=255,128,92,SmoothPlastic,0,1,Default,1;Face=246,232,214,SmoothPlastic,0,0,Box,1;Dark=34,26,66,SmoothPlastic,0,0,Box,0;Metal=150,152,186,SmoothPlastic,0,0,Box,0;Sand=112,98,146,Sand,0,0,Box,0
AlienPods|-7.884,-0.715,-6.509|7.408,13.707,6.686|GlowGoo=104,240,16,Neon,0,0,Box,1;Skin=168,58,156,SmoothPlastic,0,1,Default,1;SkinLight=240,128,190,SmoothPlastic,0,0,Box,1;Roots=74,46,116,SmoothPlastic,0,0,Box,0;Eye=250,248,252,SmoothPlastic,0,0,Box,1;Pupil=34,26,66,SmoothPlastic,0,0,Box,0
AntennaPlant|-5.127,-1.000,-4.154|5.229,21.143,5.181|GlowBulbs=104,240,16,Neon,0,0,Box,1;Stem=40,142,132,SmoothPlastic,0,0,Box,1;Leaf=110,206,120,SmoothPlastic,0,0,Box,0;Dish=246,236,224,SmoothPlastic,0,0,Box,1;DishInner=255,108,168,SmoothPlastic,0,0,Box,1;Metal=150,152,186,SmoothPlastic,0,0,Box,0
GooPool|-10.519,-0.300,-9.863|11.995,0.760,7.823|GlowGoo=104,240,16,Neon,0,0,Box,1;GlowSwirl=214,240,10,Neon,0,0,Box,0;Rim=52,138,60,SmoothPlastic,0,0,Box,1;Eye=250,248,252,SmoothPlastic,0,0,Box,1;Pupil=34,26,66,SmoothPlastic,0,0,Box,0
EscapePod|-5.907,-1.000,-6.435|5.450,10.615,7.768|GlowPorthole=10,178,255,Neon,0,0,Box,0;GlowBeacon=255,34,156,Neon,0,0,Box,0;Hull=240,238,244,SmoothPlastic,0,1,Default,0;Paint=255,96,74,SmoothPlastic,0,0,Box,1;Dark=34,26,66,SmoothPlastic,0,0,Box,0;Metal=150,152,186,SmoothPlastic,0,0,Box,0;Sand=112,98,146,Sand,0,0,Box,0
PowerCells|-5.220,-1.000,-4.526|4.377,8.858,2.923|GlowCells=104,240,16,Neon,0,0,Box,0;GlowLow=255,34,156,Neon,0,0,Box,0;Case=76,68,122,SmoothPlastic,0,1,Default,0;Metal=206,210,232,SmoothPlastic,0,0,Box,0;Band=255,190,54,SmoothPlastic,0,0,Box,0
StarGate|-24.696,-1.000,-6.433|24.696,42.400,6.433|GlowSymbols=10,178,255,Neon,0,0,Box,0;GlowGems=255,34,156,Neon,0,0,Box,0;Stone=176,158,230,SmoothPlastic,0,1,PreciseConvexDecomposition,0;StoneDark=92,74,164,SmoothPlastic,0,1,PreciseConvexDecomposition,0;Gold=255,200,72,SmoothPlastic,0,0,Box,0;Pupil=34,26,66,SmoothPlastic,0,0,Box,0
RingPlanet|-15.826,0.801,-15.705|15.826,22.721,15.705|GlowRing=255,34,156,Neon,0,0,Box,0;BandDeep=44,96,190,SmoothPlastic,0,1,Default,1;BandTeal=54,196,204,SmoothPlastic,0,0,Box,1;BandMint=176,246,214,SmoothPlastic,0,0,Box,1;RingIce=206,176,250,SmoothPlastic,0,0,Box,0;RingDust=132,96,214,SmoothPlastic,0,0,Box,0;Storm=255,146,160,SmoothPlastic,0,0,Box,1
LivingPlanet|-10.665,1.081,-9.295|11.255,21.855,11.130|GlowWindows=255,170,14,Neon,0,0,Box,0;Sea=46,146,236,SmoothPlastic,0,1,Default,1;Land=104,214,92,SmoothPlastic,0,0,Box,1;Hills=146,104,190,SmoothPlastic,0,0,Box,0;Clouds=250,252,255,SmoothPlastic,0,0,Box,1;Face=24,40,104,SmoothPlastic,0,0,Box,0;Cheeks=255,136,160,SmoothPlastic,0,0,Box,1
CosmicTree|-12.183,-1.000,-9.633|11.838,35.713,11.787|GlowLeaves=255,34,156,Neon,0,0,Box,0;GlowLeavesBlue=10,178,255,Neon,0,0,Box,0;GlowStars=255,170,14,Neon,0,0,Box,0;Trunk=150,98,214,SmoothPlastic,0,1,Default,1;TrunkLight=206,160,250,SmoothPlastic,0,0,Box,1;Leaves=92,54,186,SmoothPlastic,0,0,Box,1
GalaxyFountain|-9.135,-1.000,-9.135|9.135,23.239,9.135|GlowStars=10,178,255,Neon,0,0,Box,0;GlowGalaxy=255,34,156,Neon,0,0,Box,0;GlowCore=255,170,14,Neon,0,0,Box,0;Stone=176,158,230,SmoothPlastic,0,1,PreciseConvexDecomposition,0;StoneDark=92,74,164,SmoothPlastic,0,0,Box,0;Gold=255,200,72,SmoothPlastic,0,0,Box,0
StarCrystal|-6.016,-1.000,-5.817|6.000,19.745,6.097|GlowCrystal=10,178,255,Neon,0,0,Box,0;GlowDeep=56,66,255,Neon,0,0,Box,0;GlowTips=255,34,156,Neon,0,0,Box,0;Crystal=190,226,255,SmoothPlastic,0,0,Box,0;Rock=92,74,164,SmoothPlastic,0,1,Default,0
CometRock|-13.834,-1.000,-7.470|15.536,18.210,6.753|GlowTail=10,178,255,Neon,0,0,Box,0;GlowTailPink=255,34,156,Neon,0,0,Box,0;GlowTailDeep=56,66,255,Neon,0,0,Box,0;Ice=206,236,255,SmoothPlastic,0,0,Box,0;Rock=156,132,212,SmoothPlastic,0,1,Default,0;Crater=62,44,112,SmoothPlastic,0,0,Box,0
ZodiacPillar|-4.575,-1.000,-4.575|4.575,29.674,4.575|GlowSigns=10,178,255,Neon,0,0,Box,0;GlowStar=255,34,156,Neon,0,0,Box,0;Stone=176,158,230,SmoothPlastic,0,1,Default,0;StoneDark=92,74,164,SmoothPlastic,0,0,Box,0;Gold=255,200,72,SmoothPlastic,0,0,Box,0
StarPatch|-11.484,-0.400,-11.985|12.229,0.580,11.296|GlowDots=10,178,255,Neon,0,0,Box,0;GlowLines=56,66,255,Neon,0,0,Box,0;GlowRim=255,34,156,Neon,0,0,Box,0;Void=10,6,40,SmoothPlastic,0,0,Box,0
SkyPlanet|-48.624,0.096,-47.272|48.624,67.871,47.272|BandPeach=255,178,142,SmoothPlastic,0,0,Box,1;BandRose=246,122,160,SmoothPlastic,0,0,Box,1;BandCream=255,226,190,SmoothPlastic,0,0,Box,1;BandPlum=156,84,196,SmoothPlastic,0,0,Box,1;RingLight=255,214,200,SmoothPlastic,0,0,Box,0;RingRose=214,128,226,SmoothPlastic,0,0,Box,0
SkyMoon|-13.200,0.800,-14.224|15.051,28.400,12.950|GlowCore=10,178,255,Neon,0,0,Box,0;Moon=222,210,246,SmoothPlastic,0,0,Box,1;Inside=112,78,184,SmoothPlastic,0,0,Box,0;Crater=178,160,222,SmoothPlastic,0,0,Box,1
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
table.insert(report, ("LostSeaKit_D: %d models built clean, %d in the kit"):format(built, #home(SS, "LostSeaKit"):GetChildren()))
return table.concat(report, "\n")
