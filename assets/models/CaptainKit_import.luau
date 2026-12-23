-- Written by assets/blender/make_captain.py. Set ASSET_ID in the script to the uploaded model's id first.
local MANIFEST = {
  SharkBow={min={-1.5445,0.0,-2.6507},max={1.5445,2.66,2.6507},parts={["Skin"]={c={96,124,150},m="SmoothPlastic",t=0.0},["Teeth"]={c={250,250,246},m="SmoothPlastic",t=0.0},["Dark"]={c={28,28,38},m="SmoothPlastic",t=0.0},["Gums"]={c={214,74,92},m="SmoothPlastic",t=0.0},["EyeWhite"]={c={250,250,246},m="SmoothPlastic",t=0.0},["Belly"]={c={236,240,242},m="SmoothPlastic",t=0.0}}},
  SharkFinL={min={-1.64,0.0,-1.43},max={1.64,0.72,1.43},parts={["Skin"]={c={96,124,150},m="SmoothPlastic",t=0.0},["SkinDark"]={c={62,84,108},m="SmoothPlastic",t=0.0}}},
  SharkFinR={min={-1.64,0.0,-1.43},max={1.64,0.72,1.43},parts={["Skin"]={c={96,124,150},m="SmoothPlastic",t=0.0},["SkinDark"]={c={62,84,108},m="SmoothPlastic",t=0.0}}},
  SharkTail={min={-0.62,0.0,-2.0645},max={0.62,4.28,2.0645},parts={["Skin"]={c={96,124,150},m="SmoothPlastic",t=0.0},["SkinDark"]={c={62,84,108},m="SmoothPlastic",t=0.0}}},
  SharkMast={min={-0.45,0.0,-1.45},max={0.45,3.3,1.45},parts={["Skin"]={c={96,124,150},m="SmoothPlastic",t=0.0},["SkinDark"]={c={62,84,108},m="SmoothPlastic",t=0.0}}},
  AnglerBow={min={-1.7094,0.0,-2.05},max={1.7094,3.6787,2.05},parts={["Skin"]={c={52,46,98},m="SmoothPlastic",t=0.0},["Teeth"]={c={232,244,236},m="SmoothPlastic",t=0.0},["Dark"]={c={28,28,38},m="SmoothPlastic",t=0.0},["Mouth"]={c={120,34,84},m="SmoothPlastic",t=0.0},["Glow"]={c={90,255,220},m="Neon",t=0.0}}},
  AnglerFinL={min={-1.576,0.0,-1.27},max={1.576,2.3892,1.27},parts={["Web"]={c={92,78,160},m="SmoothPlastic",t=0.0},["Skin"]={c={52,46,98},m="SmoothPlastic",t=0.0},["Glow"]={c={90,255,220},m="Neon",t=0.0}}},
  AnglerFinR={min={-1.576,0.0,-1.27},max={1.576,2.3892,1.27},parts={["Web"]={c={92,78,160},m="SmoothPlastic",t=0.0},["Skin"]={c={52,46,98},m="SmoothPlastic",t=0.0},["Glow"]={c={90,255,220},m="Neon",t=0.0}}},
  AnglerTail={min={-0.66,0.0,-1.8413},max={0.66,4.3626,1.8413},parts={["Web"]={c={92,78,160},m="SmoothPlastic",t=0.0},["Skin"]={c={52,46,98},m="SmoothPlastic",t=0.0},["Glow"]={c={255,110,210},m="Neon",t=0.0}}},
  AnglerMast={min={-0.5231,0.0,-2.8818},max={0.5231,5.4606,2.8818},parts={["Skin"]={c={52,46,98},m="SmoothPlastic",t=0.0},["Glow"]={c={90,255,220},m="Neon",t=0.0},["Cap"]={c={92,78,160},m="SmoothPlastic",t=0.0}}},
  KrakenBow={min={-2.3851,0.0,-2.4119},max={2.3851,3.4468,2.4119},parts={["Skin"]={c={150,62,176},m="SmoothPlastic",t=0.0},["SkinDark"]={c={98,36,126},m="SmoothPlastic",t=0.0},["Suckers"]={c={255,178,206},m="SmoothPlastic",t=0.0},["Eyes"]={c={255,220,80},m="Neon",t=0.0},["Dark"]={c={28,28,38},m="SmoothPlastic",t=0.0}}},
  KrakenFinL={min={-1.1266,0.0,-1.4621},max={1.1266,1.8476,1.4621},parts={["Skin"]={c={150,62,176},m="SmoothPlastic",t=0.0},["Suckers"]={c={255,178,206},m="SmoothPlastic",t=0.0}}},
  KrakenFinR={min={-1.1266,0.0,-1.4621},max={1.1266,1.8476,1.4621},parts={["Skin"]={c={150,62,176},m="SmoothPlastic",t=0.0},["Suckers"]={c={255,178,206},m="SmoothPlastic",t=0.0}}},
  KrakenTail={min={-2.1604,0.0,-1.7483},max={2.1604,2.1847,1.7483},parts={["Skin"]={c={150,62,176},m="SmoothPlastic",t=0.0},["Suckers"]={c={255,178,206},m="SmoothPlastic",t=0.0},["SkinDark"]={c={98,36,126},m="SmoothPlastic",t=0.0}}},
  KrakenMast={min={-0.9035,0.0,-1.66},max={0.9035,5.0652,1.66},parts={["Skin"]={c={150,62,176},m="SmoothPlastic",t=0.0},["Suckers"]={c={255,178,206},m="SmoothPlastic",t=0.0},["SkinDark"]={c={98,36,126},m="SmoothPlastic",t=0.0},["Brass"]={c={255,200,70},m="Metal",t=0.0},["Glow"]={c={255,132,40},m="Neon",t=0.0}}},
  DragonBow={min={-1.9174,0.0,-2.4879},max={1.9174,4.7486,2.4879},parts={["Skin"]={c={28,168,132},m="SmoothPlastic",t=0.0},["SkinDark"]={c={16,110,96},m="SmoothPlastic",t=0.0},["Gold"]={c={255,200,70},m="Metal",t=0.0},["Teeth"]={c={250,250,246},m="SmoothPlastic",t=0.0},["Dark"]={c={28,28,38},m="SmoothPlastic",t=0.0},["Fire"]={c={255,132,40},m="Neon",t=0.0},["EyeWhite"]={c={250,250,246},m="SmoothPlastic",t=0.0}}},
  DragonFinL={min={-1.9938,0.0,-1.2847},max={1.9938,3.4523,1.2847},parts={["Web"]={c={255,120,84},m="SmoothPlastic",t=0.0},["Skin"]={c={28,168,132},m="SmoothPlastic",t=0.0}}},
  DragonFinR={min={-1.9938,0.0,-1.2847},max={1.9938,3.4523,1.2847},parts={["Web"]={c={255,120,84},m="SmoothPlastic",t=0.0},["Skin"]={c={28,168,132},m="SmoothPlastic",t=0.0}}},
  DragonTail={min={-0.6848,0.0,-2.5588},max={0.6848,4.9194,2.5588},parts={["Skin"]={c={28,168,132},m="SmoothPlastic",t=0.0},["Gold"]={c={255,200,70},m="Metal",t=0.0},["Fire"]={c={255,132,40},m="Neon",t=0.0}}},
  DragonMast={min={-1.17,0.0,-0.6},max={1.17,5.7,0.6},parts={["Gold"]={c={255,200,70},m="Metal",t=0.0},["Fire"]={c={255,132,40},m="Neon",t=0.0},["Skin"]={c={28,168,132},m="SmoothPlastic",t=0.0}}},
  CaptainHat={min={-0.98,0.0,-1.0584},max={0.98,1.0485,1.0584},parts={["Cap"]={c={250,250,246},m="SmoothPlastic",t=0.0},["Band"]={c={32,58,110},m="SmoothPlastic",t=0.0},["Gold"]={c={255,200,70},m="Metal",t=0.0},["Dark"]={c={28,28,38},m="SmoothPlastic",t=0.0}}},
  SharkHood={min={-0.992,0.0,-1.501},max={0.992,1.96,1.501},parts={["Skin"]={c={96,124,150},m="SmoothPlastic",t=0.0},["Teeth"]={c={250,250,246},m="SmoothPlastic",t=0.0},["Dark"]={c={28,28,38},m="SmoothPlastic",t=0.0},["EyeWhite"]={c={250,250,246},m="SmoothPlastic",t=0.0},["Gums"]={c={214,74,92},m="SmoothPlastic",t=0.0}}},
  AnglerHat={min={-1.45,0.0,-1.335},max={1.45,2.5095,1.335},parts={["Skin"]={c={52,46,98},m="SmoothPlastic",t=0.0},["Glow"]={c={90,255,220},m="Neon",t=0.0},["Teeth"]={c={232,244,236},m="SmoothPlastic",t=0.0},["Dark"]={c={28,28,38},m="SmoothPlastic",t=0.0},["Web"]={c={92,78,160},m="SmoothPlastic",t=0.0}}},
  KrakenHat={min={-1.1808,0.0,-1.1808},max={1.1808,2.6921,1.1808},parts={["Skin"]={c={150,62,176},m="SmoothPlastic",t=0.0},["SkinDark"]={c={98,36,126},m="SmoothPlastic",t=0.0},["Suckers"]={c={255,178,206},m="SmoothPlastic",t=0.0},["Eyes"]={c={255,220,80},m="Neon",t=0.0},["Dark"]={c={28,28,38},m="SmoothPlastic",t=0.0}}},
  DragonHelm={min={-1.4,0.0,-1.1912},max={1.4,2.3723,1.1912},parts={["Skin"]={c={28,168,132},m="SmoothPlastic",t=0.0},["SkinDark"]={c={16,110,96},m="SmoothPlastic",t=0.0},["Gold"]={c={255,200,70},m="Metal",t=0.0},["Fire"]={c={255,132,40},m="Neon",t=0.0}}},
  TurtlePack={min={-1.0652,0.0,-0.655},max={1.0652,2.7,0.655},parts={["Shell"]={c={92,170,92},m="SmoothPlastic",t=0.0},["ShellDark"]={c={54,112,66},m="SmoothPlastic",t=0.0},["Rim"]={c={222,190,120},m="SmoothPlastic",t=0.0}}},
  SharkFinPack={min={-0.375,0.0,-0.915},max={0.375,1.65,0.915},parts={["Skin"]={c={96,124,150},m="SmoothPlastic",t=0.0},["SkinDark"]={c={62,84,108},m="SmoothPlastic",t=0.0},["Strap"]={c={28,28,38},m="SmoothPlastic",t=0.0}}},
  JellyCape={min={-1.0711,0.0,-0.7909},max={1.0711,3.8767,0.7909},parts={["Bell"]={c={255,150,220},m="Glass",t=0.15},["Glow"]={c={130,230,255},m="Neon",t=0.0},["Frill"]={c={255,205,240},m="SmoothPlastic",t=0.0}}},
  DragonWings={min={-3.2734,0.0,-1.04},max={3.2734,3.1472,1.04},parts={["Web"]={c={255,120,84},m="SmoothPlastic",t=0.0},["Skin"]={c={28,168,132},m="SmoothPlastic",t=0.0},["Gold"]={c={255,200,70},m="Metal",t=0.0}}},
  PearlTrident={min={-1.7377,0.0,-0.27},max={1.7377,4.6501,0.27},parts={["Gold"]={c={255,200,70},m="Metal",t=0.0},["Pearl"]={c={235,250,255},m="Neon",t=0.0},["Strap"]={c={32,58,110},m="SmoothPlastic",t=0.0}}},
}
local KIT, IMPORT, ASSET = "CaptainKit", "CaptainKitImport", 76572333253540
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
game:GetService("ChangeHistoryService"):SetWaypoint("Build CaptainKit templates")
return table.concat(report, "\n")
