-- Written by assets/blender/make_boats.py. Set ASSET_ID in the script to the uploaded model's id first.
local MANIFEST = {
  Raft={min={-2.6147,0.0,-4.0111},max={2.6147,5.0844,4.0111},parts={["Hull"]={c={168,128,96},m="Wood",t=0.0},["Trim"]={c={226,200,146},m="Fabric",t=0.0},["Deck"]={c={176,122,80},m="WoodPlanks",t=0.0},["Accent"]={c={250,236,210},m="Fabric",t=0.0},["Mast"]={c={118,84,62},m="Wood",t=0.0},["EyeWhite"]={c={250,250,246},m="SmoothPlastic",t=0.0},["Pupil"]={c={44,46,54},m="SmoothPlastic",t=0.0}}},
  Dinghy={min={-2.51,0.0,-4.3395},max={2.51,3.25,4.3395},parts={["Hull"]={c={255,122,112},m="SmoothPlastic",t=0.0},["Trim"]={c={250,236,210},m="SmoothPlastic",t=0.0},["Deck"]={c={176,122,80},m="WoodPlanks",t=0.0},["Accent"]={c={255,196,92},m="Fabric",t=0.0},["Metal"]={c={196,200,206},m="Metal",t=0.0},["EyeWhite"]={c={250,250,246},m="SmoothPlastic",t=0.0},["Pupil"]={c={44,46,54},m="SmoothPlastic",t=0.0},["Motor"]={c={52,48,60},m="SmoothPlastic",t=0.0},["MotorMetal"]={c={196,200,206},m="Metal",t=0.0}}},
  Skiff={min={-2.2571,0.0,-5.4002},max={2.2571,3.7115,5.4002},parts={["Hull"]={c={40,180,175},m="SmoothPlastic",t=0.0},["Trim"]={c={250,236,210},m="SmoothPlastic",t=0.0},["Deck"]={c={176,122,80},m="WoodPlanks",t=0.0},["Accent"]={c={255,122,112},m="SmoothPlastic",t=0.0},["Glass"]={c={130,225,205},m="Glass",t=0.35},["Metal"]={c={196,200,206},m="Metal",t=0.0},["Dark"]={c={52,48,60},m="SmoothPlastic",t=0.0},["EyeWhite"]={c={250,250,246},m="SmoothPlastic",t=0.0},["Pupil"]={c={44,46,54},m="SmoothPlastic",t=0.0},["MotorMetal"]={c={196,200,206},m="Metal",t=0.0}}},
  Speedboat={min={-2.5837,0.0,-6.175},max={2.5837,3.1,6.175},parts={["Hull"]={c={250,236,210},m="SmoothPlastic",t=0.0},["Trim"]={c={255,122,112},m="SmoothPlastic",t=0.0},["Deck"]={c={176,122,80},m="WoodPlanks",t=0.0},["Accent"]={c={40,180,175},m="SmoothPlastic",t=0.0},["Glass"]={c={130,225,205},m="Glass",t=0.35},["Metal"]={c={196,200,206},m="Metal",t=0.0},["Dark"]={c={52,48,60},m="SmoothPlastic",t=0.0},["EyeWhite"]={c={250,250,246},m="SmoothPlastic",t=0.0},["Pupil"]={c={44,46,54},m="SmoothPlastic",t=0.0}}},
  Hydrofoil={min={-2.88,0.0,-6.175},max={2.88,4.0929,6.175},parts={["Hull"]={c={25,120,125},m="SmoothPlastic",t=0.0},["Trim"]={c={255,196,92},m="SmoothPlastic",t=0.0},["Accent"]={c={90,255,220},m="Neon",t=0.0},["Glass"]={c={130,225,205},m="Glass",t=0.3},["Metal"]={c={196,200,206},m="Metal",t=0.0},["Dark"]={c={52,48,60},m="SmoothPlastic",t=0.0},["EyeWhite"]={c={250,250,246},m="SmoothPlastic",t=0.0},["Pupil"]={c={44,46,54},m="SmoothPlastic",t=0.0}}},
  JetBoat={min={-2.7077,0.0,-6.8},max={2.7077,3.4,6.8},parts={["Hull"]={c={220,88,96},m="SmoothPlastic",t=0.0},["Trim"]={c={250,236,210},m="SmoothPlastic",t=0.0},["Accent"]={c={255,196,92},m="Neon",t=0.0},["Glass"]={c={130,225,205},m="Glass",t=0.3},["Metal"]={c={196,200,206},m="Metal",t=0.0},["Dark"]={c={52,48,60},m="SmoothPlastic",t=0.0},["EyeWhite"]={c={250,250,246},m="SmoothPlastic",t=0.0},["Pupil"]={c={44,46,54},m="SmoothPlastic",t=0.0}}},
  StormCruiser={min={-3.023,0.0,-7.961},max={3.023,5.8,7.961},parts={["Hull"]={c={44,46,54},m="SmoothPlastic",t=0.0},["Trim"]={c={40,180,175},m="SmoothPlastic",t=0.0},["Accent"]={c={90,255,220},m="Neon",t=0.0},["Deck"]={c={176,122,80},m="WoodPlanks",t=0.0},["Cabin"]={c={250,236,210},m="SmoothPlastic",t=0.0},["Glass"]={c={130,225,205},m="Glass",t=0.3},["Metal"]={c={196,200,206},m="Metal",t=0.0},["Dark"]={c={52,48,60},m="SmoothPlastic",t=0.0},["EyeWhite"]={c={250,250,246},m="SmoothPlastic",t=0.0},["Pupil"]={c={44,46,54},m="SmoothPlastic",t=0.0},["MotorMetal"]={c={196,200,206},m="Metal",t=0.0}}},
  ClawCrane={min={-1.195,0.0,-0.55},max={1.195,3.3783,0.55},parts={["Metal"]={c={196,200,206},m="Metal",t=0.0},["Arm"]={c={255,196,92},m="SmoothPlastic",t=0.0},["Dark"]={c={52,48,60},m="SmoothPlastic",t=0.0},["Rope"]={c={226,200,146},m="Fabric",t=0.0}}},
  ClawHead={min={-0.8483,0.0,-0.8358},max={0.8483,2.2276,0.8358},parts={["Metal"]={c={196,200,206},m="Metal",t=0.0},["Fingers"]={c={52,48,60},m="SmoothPlastic",t=0.0},["Tips"]={c={255,122,112},m="SmoothPlastic",t=0.0},["Glow"]={c={90,255,220},m="Neon",t=0.0}}},
  Workshop={min={-6.05,0.0,-8.4625},max={6.05,7.8222,8.4625},parts={["Floor"]={c={176,122,80},m="WoodPlanks",t=0.0},["Posts"]={c={168,128,96},m="Wood",t=0.0},["Slats"]={c={118,84,62},m="WoodPlanks",t=0.0},["Lips"]={c={40,180,175},m="SmoothPlastic",t=0.0},["BeltSkin"]={c={44,46,54},m="Rubber",t=0.0},["Metal"]={c={196,200,206},m="Metal",t=0.0},["Pads"]={c={255,122,112},m="SmoothPlastic",t=0.0},["Panel"]={c={250,236,210},m="SmoothPlastic",t=0.0},["Frame"]={c={40,180,175},m="SmoothPlastic",t=0.0},["Rope"]={c={226,200,146},m="Fabric",t=0.0},["Glow"]={c={90,255,220},m="Neon",t=0.0},["Crates"]={c={118,84,62},m="WoodPlanks",t=0.0}}},
  PaddleWheel={min={-0.6,0.0,-2.2},max={0.6,4.4,2.2},parts={["Rim"]={c={176,122,80},m="Wood",t=0.0},["Paddles"]={c={255,122,112},m="SmoothPlastic",t=0.0},["Hub"]={c={196,200,206},m="Metal",t=0.0}}},
}
local KIT, IMPORT, ASSET = "BoatKit", "BoatKitImport", 120580021748231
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
game:GetService("ChangeHistoryService"):SetWaypoint("Build BoatKit templates")
return table.concat(report, "\n")
