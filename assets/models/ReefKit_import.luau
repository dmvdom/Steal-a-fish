-- Written by assets/blender/make_reefs.py. Set ASSET below to the uploaded model's id first.
local MANIFEST = {
  ReefBrainCoral={min={-2.0345,0.0,-2.0302},max={2.0345,1.4547,2.0302},parts={["Body"]={c={255,118,140},m="SmoothPlastic",t=0.0},["Ridges"]={c={205,72,108},m="SmoothPlastic",t=0.0}}},
  ReefFanCoral={min={-3.9151,0.0,-1.1409},max={3.9151,5.9232,1.1409},parts={["Fan"]={c={255,118,140},m="SmoothPlastic",t=0.0},["Web"]={c={255,206,192},m="SmoothPlastic",t=0.0},["Base"]={c={198,160,138},m="Rock",t=0.0}}},
  ReefBranchCoral={min={-1.539,0.0,-1.6157},max={1.539,4.1382,1.6157},parts={["Branches"]={c={255,118,140},m="SmoothPlastic",t=0.0},["Tips"]={c={255,206,192},m="SmoothPlastic",t=0.0},["Base"]={c={205,72,108},m="SmoothPlastic",t=0.0}}},
  ReefTubeCoral={min={-1.3814,0.0,-1.7432},max={1.3814,3.651,1.7432},parts={["Tubes"]={c={255,118,140},m="SmoothPlastic",t=0.0},["Rims"]={c={255,206,192},m="SmoothPlastic",t=0.0},["Inside"]={c={205,72,108},m="SmoothPlastic",t=0.0}}},
  ReefAnemone={min={-1.8204,0.0,-1.86},max={1.8204,2.404,1.86},parts={["Column"]={c={200,90,110},m="SmoothPlastic",t=0.0},["Disc"]={c={255,206,192},m="SmoothPlastic",t=0.0},["Tentacles"]={c={255,168,120},m="SmoothPlastic",t=0.0}}},
  ReefSeaGrass={min={-1.3688,0.0,-1.274},max={1.3688,3.4884,1.274},parts={["Blades"]={c={96,182,132},m="SmoothPlastic",t=0.0}}},
  ReefStarfish={min={-1.0553,0.0,-1.0937},max={1.0553,0.4978,1.0937},parts={["Body"]={c={255,122,72},m="SmoothPlastic",t=0.0},["Dots"]={c={255,228,190},m="SmoothPlastic",t=0.0}}},
  ReefClam={min={-1.6,0.0,-1.3089},max={1.6,2.8349,1.3089},parts={["Shell"]={c={244,228,206},m="Marble",t=0.0},["Mantle"]={c={50,196,196},m="SmoothPlastic",t=0.0},["Pearl"]={c={255,246,236},m="Marble",t=0.0}}},
  ReefRockCluster={min={-4.1476,0.0,-3.3404},max={4.1476,3.565,3.3404},parts={["Rock"]={c={198,160,138},m="Rock",t=0.0},["RockDark"]={c={146,110,112},m="Rock",t=0.0},["Crust"]={c={255,150,96},m="SmoothPlastic",t=0.0},["Moss"]={c={120,176,120},m="Grass",t=0.0}}},
  ReefRockSpire={min={-2.4556,0.0,-2.4785},max={2.4556,6.5983,2.4785},parts={["Rock"]={c={198,160,138},m="Rock",t=0.0},["RockDark"]={c={146,110,112},m="Rock",t=0.0},["Crust"]={c={255,150,96},m="SmoothPlastic",t=0.0},["Moss"]={c={120,176,120},m="Grass",t=0.0}}},
  ReefFloor={min={-30.0,0.0,-30.0},max={30.0,0.8027,30.0},parts={["Sand"]={c={244,226,188},m="Sand",t=0.0},["Patches"]={c={242,196,178},m="Sand",t=0.0},["Shells"]={c={250,240,224},m="Marble",t=0.0},["Rubble"]={c={255,196,188},m="SmoothPlastic",t=0.0},["Glass"]={c={90,216,200},m="SmoothPlastic",t=0.25},["GlassWarm"]={c={255,186,106},m="SmoothPlastic",t=0.25},["Pebbles"]={c={186,166,162},m="Pebble",t=0.0}}},
  ReefKelpTall={min={-3.5212,0.0,-3.248},max={3.5212,17.3373,3.248},parts={["Stipe"]={c={52,110,56},m="SmoothPlastic",t=0.0},["Blades"]={c={86,160,72},m="SmoothPlastic",t=0.0},["Bulbs"]={c={226,196,70},m="SmoothPlastic",t=0.0}}},
  ReefCoralSpire={min={-3.4565,0.0,-3.8333},max={3.4565,15.7308,3.8333},parts={["Spire"]={c={255,118,140},m="SmoothPlastic",t=0.0},["Arms"]={c={205,72,108},m="SmoothPlastic",t=0.0},["Tips"]={c={255,206,192},m="SmoothPlastic",t=0.0},["Crust"]={c={255,150,96},m="SmoothPlastic",t=0.0}}},
  ReefCoralArch={min={-9.5938,0.0,-2.3815},max={9.5938,12.4083,2.3815},parts={["Rock"]={c={198,160,138},m="Rock",t=0.0},["Coral"]={c={255,118,140},m="SmoothPlastic",t=0.0},["Tips"]={c={255,206,192},m="SmoothPlastic",t=0.0},["Moss"]={c={120,176,120},m="Grass",t=0.0}}},
  ReefShipwreck={min={-25.0505,0.0,-7.7856},max={25.0505,21.3383,7.7856},parts={["Hull"]={c={96,70,52},m="WoodPlanks",t=0.0},["Planks"]={c={146,104,72},m="Wood",t=0.0},["Mast"]={c={146,104,72},m="Wood",t=0.0},["Sail"]={c={222,210,182},m="Fabric",t=0.0},["Metal"]={c={66,68,76},m="Metal",t=0.0},["Barnacles"]={c={255,150,96},m="SmoothPlastic",t=0.0},["Coral"]={c={255,118,140},m="SmoothPlastic",t=0.0}}},
  ReefBarrel={min={-1.2,0.0,-1.12},max={1.2,2.24,1.12},parts={["Wood"]={c={146,104,72},m="Wood",t=0.0},["Metal"]={c={66,68,76},m="Metal",t=0.0}}},
  ReefCrate={min={-1.35,0.0,-1.35},max={1.35,2.6,1.35},parts={["Wood"]={c={146,104,72},m="Wood",t=0.0},["Edges"]={c={96,70,52},m="WoodPlanks",t=0.0}}},
  ReefCannon={min={-2.3289,0.0,-1.0},max={2.3289,1.928,1.0},parts={["Metal"]={c={66,68,76},m="Metal",t=0.0},["Wood"]={c={96,70,52},m="WoodPlanks",t=0.0}}},
  ReefAnchor={min={-5.2746,0.0,-1.4},max={5.2746,6.7892,1.4},parts={["Metal"]={c={66,68,76},m="Metal",t=0.0},["Barnacles"]={c={255,150,96},m="SmoothPlastic",t=0.0}}},
  ReefTreasure={min={-2.4106,0.0,-2.3369},max={2.4106,3.2108,2.3369},parts={["Wood"]={c={146,104,72},m="Wood",t=0.0},["Metal"]={c={66,68,76},m="Metal",t=0.0},["Gold"]={c={255,200,60},m="Foil",t=0.0}}},
  ReefVentChimney={min={-3.7684,0.0,-3.3349},max={3.7684,11.5319,3.3349},parts={["Basalt"]={c={58,50,52},m="Basalt",t=0.0},["Lava"]={c={255,112,30},m="Neon",t=0.0}}},
  ReefBasaltColumns={min={-2.7748,0.0,-2.8195},max={2.7748,6.2185,2.8195},parts={["Basalt"]={c={58,50,52},m="Basalt",t=0.0},["Tops"]={c={146,110,112},m="Rock",t=0.0}}},
  ReefLavaCrack={min={-5.8179,0.0,-1.5886},max={5.8179,0.25,1.5886},parts={["Lava"]={c={255,112,30},m="Neon",t=0.0},["Rim"]={c={58,50,52},m="Basalt",t=0.0}}},
  ReefCrystalCluster={min={-2.4764,0.0,-2.4218},max={2.4764,7.0506,2.4218},parts={["Crystals"]={c={120,220,255},m="SmoothPlastic",t=0.15},["CrystalsDeep"]={c={170,120,255},m="SmoothPlastic",t=0.0},["Rock"]={c={146,110,112},m="Rock",t=0.0}}},
  ReefStalagmite={min={-2.2206,0.0,-2.1329},max={2.2206,8.1818,2.1329},parts={["Rock"]={c={198,160,138},m="Rock",t=0.0},["Drips"]={c={146,110,112},m="Rock",t=0.0}}},
  ReefGlowMushroom={min={-1.1124,0.0,-1.5482},max={1.1124,3.1076,1.5482},parts={["Stems"]={c={244,228,206},m="Marble",t=0.0},["Caps"]={c={120,220,255},m="SmoothPlastic",t=0.15},["Spots"]={c={90,255,220},m="Neon",t=0.0}}},
  ReefWhaleSkull={min={-3.9992,0.0,-8.696},max={3.9992,4.6788,8.696},parts={["Bone"]={c={232,224,204},m="Marble",t=0.0},["Sockets"]={c={146,110,112},m="Rock",t=0.0}}},
  ReefRibcage={min={-8.667,0.0,-18.872},max={8.667,13.1109,18.872},parts={["Bone"]={c={232,224,204},m="Marble",t=0.0}}},
  ReefGlowStalk={min={-1.0031,0.0,-0.8447},max={1.0031,5.9988,0.8447},parts={["Stalks"]={c={70,58,96},m="SmoothPlastic",t=0.0},["Bulbs"]={c={90,255,220},m="Neon",t=0.0}}},
  ReefLollipop={min={-2.077,0.0,-0.5502},max={2.077,8.4,0.5502},parts={["Stick"]={c={255,250,246},m="SmoothPlastic",t=0.0},["Candy"]={c={255,140,196},m="SmoothPlastic",t=0.0},["Swirl"]={c={255,250,246},m="SmoothPlastic",t=0.0}}},
  ReefGlitchCubes={min={-2.4981,0.0,-2.6583},max={2.4981,9.457,2.6583},parts={["Cubes"]={c={255,118,140},m="SmoothPlastic",t=0.0},["Dark"]={c={205,72,108},m="SmoothPlastic",t=0.0},["Slices"]={c={255,206,192},m="SmoothPlastic",t=0.0}}},
}
local KIT, IMPORT, ASSET = "ReefKit", "ReefKitImport", 89983351808302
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
