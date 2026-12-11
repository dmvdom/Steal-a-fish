-- Written by assets/blender/make_small_fish.py. Set ASSET below to the uploaded model's id first.
local MANIFEST = {
  SmallFishMinnow={hinge=0.4600,min={-0.1732,-0.2800,-1.0000},max={0.1732,0.3400,0.9600}},
  SmallFishTang={hinge=0.4100,min={-0.1729,-0.4600,-1.0000},max={0.1729,0.5600,0.9100}},
  SmallFishAngel={hinge=0.3100,min={-0.1604,-0.8000,-0.8500},max={0.1604,0.8200,0.8600}},
  SmallFishBanded={hinge=0.3600,min={-0.2282,-0.3297,-0.9500},max={0.2282,0.4800,0.8600}},
  SmallFishPuffer={hinge=0.4400,min={-0.4367,-0.5379,-0.8500},max={0.4367,0.4103,0.8400}},
  SmallFishButterfly={hinge=0.3100,min={-0.1728,-0.5000,-0.9500},max={0.1728,0.6200,0.7600}},
  SmallFishNeedle={hinge=0.5700,min={-0.1225,-0.2000,-1.0500},max={0.1225,0.2000,0.9500}},
}
local KIT, IMPORT, ASSET = "SmallFishKit", "SmallFishKitImport", 81589411925132
-- Run in Edit after inserting the uploaded model as ServerStorage.SmallFishKitImport. Builds clean
-- templates into ReplicatedStorage.SmallFishKit (the client clones them): Model per fish with parts
-- Body / Accent / Eyes / Tail in Roblox coords (nose -Z, centre at the origin), attribute Hinge = tail
-- root z. Nothing collides, queries or casts shadows.
local SS = game:GetService("ServerStorage")
local RS = game:GetService("ReplicatedStorage")
local src = SS:FindFirstChild(IMPORT)
assert(src, IMPORT .. " missing")
local folder = RS:FindFirstChild(KIT) or Instance.new("Folder")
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
	if #parts ~= 4 then
		table.insert(report, ("PARTS %s %d"):format(name, #parts))
		if #parts == 0 then
			continue
		end
	end
	local refCF = parts[1].CFrame
	local tpl = Instance.new("Model")
	tpl.Name = name
	for _, p in parts do
		local np = p:Clone()
		for _, c in np:GetChildren() do
			c:Destroy()
		end
		np.Name = p.Name:match("__(.+)$")
		np.CFrame = FLIP * refCF:ToObjectSpace(p.CFrame)
		np.Anchored = true
		np.CanCollide, np.CanQuery, np.CanTouch, np.CastShadow = false, false, false, false
		np.Massless = true
		np.Material = Enum.Material.SmoothPlastic
		pcall(function()
			np.CollisionFidelity = Enum.CollisionFidelity.Box
		end)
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
	tpl:SetAttribute("Hinge", info.hinge)
	local body = tpl:FindFirstChild("Body")
	if body then
		tpl.PrimaryPart = body
	end
	local eyes = tpl:FindFirstChild("Eyes")
	local tail = tpl:FindFirstChild("Tail")
	table.insert(report, ("%s eyesZ=%.2f tailZ=%.2f size=(%.2f,%.2f,%.2f)"):format(name, eyes and eyes.Position.Z or 0, tail and tail.Position.Z or 0, (mx - mn).X, (mx - mn).Y, (mx - mn).Z))
	tpl.Parent = folder
end
folder.Parent = RS
src:Destroy()
table.insert(report, KIT .. " templates=" .. #folder:GetChildren())
game:GetService("ChangeHistoryService"):SetWaypoint("Build SmallFishKit templates")
return table.concat(report, "\n")
