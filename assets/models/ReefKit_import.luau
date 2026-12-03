-- Written by assets/blender/make_reefs.py. Set ASSET below to the uploaded model's id first.
local MANIFEST = {
  ReefBrainCoral={min={-2.0345,0.0,-2.0302},max={2.0345,1.4547,2.0302},parts={["Body"]={c={255,118,140},m="SmoothPlastic",t=0.0},["Ridges"]={c={205,72,108},m="SmoothPlastic",t=0.0}}},
  ReefFanCoral={min={-3.9151,0.0,-1.1409},max={3.9151,5.9232,1.1409},parts={["Fan"]={c={255,118,140},m="SmoothPlastic",t=0.0},["Web"]={c={255,206,192},m="SmoothPlastic",t=0.0},["Base"]={c={198,160,138},m="Rock",t=0.0}}},
  ReefBranchCoral={min={-1.539,0.0,-1.6157},max={1.539,4.1382,1.6157},parts={["Branches"]={c={255,118,140},m="SmoothPlastic",t=0.0},["Tips"]={c={255,206,192},m="SmoothPlastic",t=0.0},["Base"]={c={205,72,108},m="SmoothPlastic",t=0.0}}},
  ReefTubeCoral={min={-1.3528,0.0,-1.7432},max={1.3528,3.651,1.7432},parts={["Tubes"]={c={255,118,140},m="SmoothPlastic",t=0.0},["Rims"]={c={255,206,192},m="SmoothPlastic",t=0.0},["Inside"]={c={205,72,108},m="SmoothPlastic",t=0.0}}},
  ReefAnemone={min={-1.8367,0.0,-1.8354},max={1.8367,2.2797,1.8354},parts={["Column"]={c={200,90,110},m="SmoothPlastic",t=0.0},["Disc"]={c={255,206,192},m="SmoothPlastic",t=0.0},["Tentacles"]={c={255,168,120},m="SmoothPlastic",t=0.0}}},
  ReefSeaGrass={min={-1.3688,0.0,-1.1515},max={1.3688,3.4884,1.1515},parts={["Blades"]={c={96,182,132},m="SmoothPlastic",t=0.0}}},
  ReefStarfish={min={-1.0553,0.0,-1.0937},max={1.0553,0.4978,1.0937},parts={["Body"]={c={255,122,72},m="SmoothPlastic",t=0.0},["Dots"]={c={255,228,190},m="SmoothPlastic",t=0.0}}},
  ReefClam={min={-1.6,0.0,-1.3089},max={1.6,2.8349,1.3089},parts={["Shell"]={c={244,228,206},m="Marble",t=0.0},["Mantle"]={c={50,196,196},m="SmoothPlastic",t=0.0},["Pearl"]={c={255,246,236},m="Marble",t=0.0}}},
  ReefRockCluster={min={-4.1504,0.0,-3.1232},max={4.1504,3.5223,3.1232},parts={["Rock"]={c={198,160,138},m="Rock",t=0.0},["RockDark"]={c={146,110,112},m="Rock",t=0.0},["Crust"]={c={255,150,96},m="SmoothPlastic",t=0.0},["Moss"]={c={120,176,120},m="Grass",t=0.0}}},
  ReefRockSpire={min={-2.5993,0.0,-2.5916},max={2.5993,6.5817,2.5916},parts={["Rock"]={c={198,160,138},m="Rock",t=0.0},["RockDark"]={c={146,110,112},m="Rock",t=0.0},["Crust"]={c={255,150,96},m="SmoothPlastic",t=0.0},["Moss"]={c={120,176,120},m="Grass",t=0.0}}},
  ReefFloor={min={-30.0,0.0,-30.0},max={30.0,0.8538,30.0},parts={["Sand"]={c={244,226,188},m="Sand",t=0.0},["Patches"]={c={242,196,178},m="Sand",t=0.0},["Shells"]={c={250,240,224},m="Marble",t=0.0},["Rubble"]={c={255,196,188},m="SmoothPlastic",t=0.0},["Glass"]={c={90,216,200},m="SmoothPlastic",t=0.25},["GlassWarm"]={c={255,186,106},m="SmoothPlastic",t=0.25},["Pebbles"]={c={186,166,162},m="Pebble",t=0.0}}},
}
local KIT, IMPORT, ASSET = "ReefKit", "ReefKitImport", 131008795983209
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
			np.CastShadow = spec.t == 0 and name ~= "ReefFloor"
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
game:GetService("ChangeHistoryService"):SetWaypoint("Build ReefKit templates")
return table.concat(report, "\n")
