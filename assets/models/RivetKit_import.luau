-- Written by assets/blender/make_rivet_garage.py. Run in Studio (Edit) after inserting the uploaded RivetKit.glb as
-- ServerStorage.RivetKitImport. Safe to run again: it replaces only ServerStorage.RivetKit.RivetGarage.
-- The finished template: pivot = bottom centre, FRONT (counter, sign, customers) = -Z of the pivot, so
-- template:PivotTo(spot) with a spot that looks at the customers is right WITHOUT an extra half turn.
-- (Unlike the older ServerStorage.FishermanKit, whose stall faces +Z.) The mesh parts themselves keep the importer's
-- half turn, so the customers' side of SignBoard is its Back face: use the attribute SignFace for the SurfaceGui.
-- one line: name|box min|box max|part=r,g,b,material,transparency,collide(0/1),fidelity,centre x,y,z;...
local MANIFEST = [==[
RivetGarage|-8.343,-0.001,-4.940|8.144,14.774,4.744|Floor=196,146,96,WoodPlanks,0,1,Box,0.000,0.175,0.000;Posts=122,82,54,Wood,0,1,PreciseConvexDecomposition,0.000,5.075,0.050;Frame=122,82,54,Wood,0,0,Box,-0.099,5.926,-0.300;Wall=176,122,80,WoodPlanks,0,1,Box,0.000,5.050,3.260;Counter=34,150,148,Wood,0,1,Box,0.000,1.625,-1.980;CounterTop=226,178,120,Wood,0,1,PreciseConvexDecomposition,-0.050,3.050,-0.230;LightWood=226,178,120,WoodPlanks,0,0,Box,-1.387,6.560,0.975;Pegboard=246,224,184,SmoothPlastic,0,0,Box,0.000,5.750,3.100;AwningTeal=40,180,175,Fabric,0,0,Box,0.000,9.205,-0.180;AwningCream=252,240,216,Fabric,0,0,Box,0.000,9.205,-0.180;SignFrame=150,100,62,Wood,0,0,Box,0.000,10.200,-4.295;SignBoard=24,34,66,SmoothPlastic,0,0,Box,0.000,10.200,-4.320;Hull=40,180,175,SmoothPlastic,0,0,Box,-0.609,8.549,-0.470;Cream=250,236,210,SmoothPlastic,0,0,Box,1.037,7.209,-0.123;Coral=255,112,100,SmoothPlastic,0,0,Box,-1.151,7.150,0.275;Brass=240,180,60,Metal,0,0,Box,1.164,6.177,0.077;Propeller=250,190,66,Metal,0,0,Box,5.300,10.720,-3.500;Steel=192,200,210,Metal,0,0,Box,0.604,6.909,0.560;Dark=44,46,56,SmoothPlastic,0,0,Box,-0.108,7.755,0.085;Tyres=52,54,64,SmoothPlastic,0,1,Default,-7.290,0.699,-1.679;EyeWhite=252,252,248,SmoothPlastic,0,0,Box,-1.478,6.952,0.176;Sun=255,204,64,SmoothPlastic,0,0,Box,0.085,4.346,-0.059;Blue=66,130,226,SmoothPlastic,0,0,Box,-0.398,7.549,-0.204;Violet=150,96,226,SmoothPlastic,0,0,Box,-1.352,2.634,-0.261;GlowLamps=255,214,130,Neon,0,0,Box,0.000,7.955,-3.325
]==]
local SS = game:GetService("ServerStorage")
local src = SS:FindFirstChild("RivetKitImport")
assert(src, "RivetKitImport missing")
local folder = SS:FindFirstChild("RivetKit")
if not folder then
	folder = Instance.new("Folder")
	folder.Name = "RivetKit"
	folder.Parent = SS
end
local found = {}
for _, d in src:GetDescendants() do
	if d:IsA("MeshPart") then
		local part = d.Name:match("^RivetGarage__(.+)$")
		if part then
			found[part] = d
		end
	end
end
local FLIP = CFrame.Angles(0, math.pi, 0) -- the importer hands meshes over turned half round
local report, bad = {}, 0
local function v3(a, b, c)
	return Vector3.new(tonumber(a), tonumber(b), tonumber(c))
end
local name, lo, hi, list = MANIFEST:match("([^|\n]+)|([^|]+)|([^|]+)|([^\n]+)")
local lowest, highest = v3(table.unpack(lo:split(","))), v3(table.unpack(hi:split(",")))
local tpl = Instance.new("Model")
tpl.Name = name
local ref, want, count = nil, {}, 0
for item in list:gmatch("[^;]+") do
	local part, spec = item:match("^(.-)=(.+)$")
	local s = spec:split(",")
	local p = found[part]
	if not p then
		table.insert(report, "NO PART " .. part)
		bad += 1
		continue
	end
	count += 1
	want[part] = v3(s[8], s[9], s[10])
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
assert(count > 0, "RivetKitImport holds no RivetGarage__ meshes")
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
-- checks: whole size, and every part where Blender had it (this also catches a stand that faces the wrong way)
if ((mx - mn) - (highest - lowest)).Magnitude > 0.2 then
	table.insert(report, ("SIZE is %s, should be %s"):format(tostring(mx - mn), tostring(highest - lowest)))
	bad += 1
end
for _, p in tpl:GetChildren() do
	local off = (p.Position - want[p.Name]).Magnitude
	if off > 0.15 then
		table.insert(report, ("%s is %.2f studs off"):format(p.Name, off))
		bad += 1
	end
end
local sign = tpl:FindFirstChild("SignBoard")
if sign then
	-- which face of the part looks at the customers (-Z)
	local front = if sign.CFrame.LookVector.Z < -0.9 then "Front" elseif sign.CFrame.LookVector.Z > 0.9 then "Back" else "?"
	sign:SetAttribute("SignFace", front)
	table.insert(report, ("SignBoard at %s, customers see its %s face"):format(tostring(sign.Position), front))
	if sign.Position.Z > 0 or front == "?" then
		table.insert(report, "FACES THE WRONG WAY")
		bad += 1
	end
end
tpl:SetAttribute("RivetAt", Vector3.new(0, 0.35, 1.15)) -- his feet, from the pivot; he looks to -Z
local was = folder:FindFirstChild(name)
if was then
	was:Destroy()
end
tpl.Parent = folder
if bad == 0 then
	src:Destroy()
end
table.insert(report, ("RivetKit.%s: %d parts, %s, front = -Z of the pivot"):format(name, count, if bad == 0 then "clean" else bad .. " problems (RivetKitImport kept)"))
local text = table.concat(report, "\n")
print(text)
return text
