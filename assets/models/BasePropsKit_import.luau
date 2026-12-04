-- Written by assets/blender/make_base_props.py. Set ASSET below to the uploaded model's id first.
local MANIFEST = {
  ClaimSign={min={-4.1018,0.0,-0.7152},max={4.1018,8.4914,0.7152},parts={["Posts"]={c={168,128,96},m="Wood",t=0.0},["Board"]={c={118,84,62},m="WoodPlanks",t=0.0},["Panel"]={c={250,236,210},m="SmoothPlastic",t=0.0},["Frame"]={c={40,180,175},m="SmoothPlastic",t=0.0},["Rope"]={c={226,200,146},m="Fabric",t=0.0},["Floats"]={c={130,225,205},m="Glass",t=0.15},["Shell"]={c={255,122,112},m="SmoothPlastic",t=0.0},["Rocks"]={c={196,142,120},m="Rock",t=0.0}}},
  Treadmill={min={-2.36,0.0,-5.56},max={2.36,4.6308,5.56},parts={["Deck"]={c={176,122,80},m="WoodPlanks",t=0.0},["Lips"]={c={40,180,175},m="SmoothPlastic",t=0.0},["BeltSkin"]={c={44,46,54},m="Rubber",t=0.0},["Rollers"]={c={196,200,206},m="Metal",t=0.0},["Hood"]={c={255,122,112},m="SmoothPlastic",t=0.0},["HoodTrim"]={c={220,88,96},m="SmoothPlastic",t=0.0},["Uprights"]={c={196,200,206},m="Metal",t=0.0},["Grips"]={c={52,48,60},m="Fabric",t=0.0},["Console"]={c={25,120,125},m="SmoothPlastic",t=0.0},["Screen"]={c={90,255,220},m="Neon",t=0.0},["Feet"]={c={52,48,60},m="SmoothPlastic",t=0.0},["Shell"]={c={250,236,210},m="SmoothPlastic",t=0.0}}},
  TreadmillBoard={min={-2.9335,0.0,-0.7025},max={2.9335,6.5049,0.7025},parts={["Posts"]={c={168,128,96},m="Wood",t=0.0},["Board"]={c={118,84,62},m="WoodPlanks",t=0.0},["Panel"]={c={250,236,210},m="SmoothPlastic",t=0.0},["Frame"]={c={40,180,175},m="SmoothPlastic",t=0.0},["Rope"]={c={226,200,146},m="Fabric",t=0.0},["Floats"]={c={130,225,205},m="Glass",t=0.15},["Shell"]={c={255,122,112},m="SmoothPlastic",t=0.0},["Rocks"]={c={196,142,120},m="Rock",t=0.0}}},
}
local KIT, IMPORT, ASSET = "BasePropsKit", "BasePropsKitImport", 80659913087815
local SS = game:GetService("ServerStorage")
local src = SS:FindFirstChild(IMPORT)
assert(src, IMPORT .. " missing")
local folder = SS:FindFirstChild(KIT) or Instance.new("Folder")
folder.Name = KIT
folder:ClearAllChildren()
folder:SetAttribute("AssetId", ASSET)
local FLIP = CFrame.Angles(0, math.pi, 0)
local report = {}
for name, info in MANIFEST do
	local parts = {}
	for _, d in src:GetDescendants() do
		if d:IsA("MeshPart") and d.Name:match("^(.-)__") == name then
			table.insert(parts, d)
		end
	end
	if #parts == 0 then
		table.insert(report, "MISSING " .. name)
		continue
	end
	local refCF = parts[1].CFrame
	local tpl = Instance.new("Model")
	tpl.Name = name
	for _, p in parts do
		local suffix = p.Name:match("__(.+)$")
		local spec = info.parts[suffix]
		local np = p:Clone()
		for _, c in np:GetChildren() do
			c:Destroy()
		end
		np.Name = suffix
		np.CFrame = FLIP * refCF:ToObjectSpace(p.CFrame)
		np.Anchored = true
		np.CanCollide = false
		np.CanQuery = false
		np.CanTouch = false
		np.Massless = true
		pcall(function()
			np.CollisionFidelity = Enum.CollisionFidelity.Box
		end)
		if spec then
			np.Color = Color3.fromRGB(spec.c[1], spec.c[2], spec.c[3])
			np.Material = Enum.Material[spec.m]
			np.Transparency = spec.t
			np.CastShadow = spec.t == 0 and true
		else
			table.insert(report, "NO SPEC " .. name .. "." .. tostring(suffix))
		end
		np.Parent = tpl
	end
	local mn, mx = Vector3.one * math.huge, -Vector3.one * math.huge
	for _, p in tpl:GetChildren() do
		local h = p.Size / 2
		for _, sx in { -1, 1 } do
			for _, sy in { -1, 1 } do
				for _, sz in { -1, 1 } do
					local w = p.CFrame:PointToWorldSpace(Vector3.new(h.X * sx, h.Y * sy, h.Z * sz))
					mn, mx = mn:Min(w), mx:Max(w)
				end
			end
		end
	end
	local origin = mn - Vector3.new(info.min[1], info.min[2], info.min[3])
	for _, p in tpl:GetChildren() do
		p.CFrame = p.CFrame - origin
	end
	tpl.WorldPivot = CFrame.new()
	tpl.Parent = folder
	local want = Vector3.new(info.max[1] - info.min[1], info.max[2] - info.min[2], info.max[3] - info.min[3])
	if ((mx - mn) - want).Magnitude > 0.15 then
		table.insert(report, string.format("SIZE MISMATCH %s got (%.2f,%.2f,%.2f) want (%.2f,%.2f,%.2f)", name, (mx - mn).X, (mx - mn).Y, (mx - mn).Z, want.X, want.Y, want.Z))
	end
	local n = 0
	for _ in info.parts do
		n += 1
	end
	if n ~= #tpl:GetChildren() then
		table.insert(report, ("PARTCOUNT %s got %d want %d"):format(name, #tpl:GetChildren(), n))
	end
end
folder.Parent = SS
src:Destroy()
table.insert(report, KIT .. " templates=" .. #folder:GetChildren())
game:GetService("ChangeHistoryService"):SetWaypoint("Build BasePropsKit templates")
return table.concat(report, "\n")
