"""Writes assets/models/LostSeaKit_<X>_import.luau from LostSeaKit_<X>_manifest.json (plain Python, no Blender).

    python assets/blender/lostsea_import.py A B C D P

Run the result in Studio (Edit) after inserting the uploaded LostSeaKit_<X>.glb as
ServerStorage.LostSeaKitImport. It fills ServerStorage.LostSeaKit, where Map/LostSea.luau looks.
Models that the client animates go where it can see them: Sky* -> ReplicatedStorage.LostSky (client/LostSeaFx),
the loose parts of the dragon gate -> ReplicatedStorage.LostPortal (client/MysticPortal).
"""
import json
import os
import sys

models = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")

LUAU = '''-- Written by assets/blender/lostsea_import.py. Run in Studio (Edit) after inserting the uploaded
-- LostSeaKit_%(kit)s.glb as ServerStorage.LostSeaKitImport. Safe to run again: it replaces only its own models.
-- one line per model: name|box min|box max|part=r,g,b,material,transparency,collide(0/1),fidelity,smooth(0/1);...
local MANIFEST = [==[
%(rows)s]==]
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
for line in MANIFEST:gmatch("[^\\n]+") do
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
			local c = p.CFrame:PointToWorldSpace(Vector3.new(if k %% 2 == 0 then h.X else -h.X, if k // 2 %% 2 == 0 then h.Y else -h.Y, if k // 4 == 0 then h.Z else -h.Z))
			mn, mx = mn:Min(c), mx:Max(c)
		end
	end
	for _, p in tpl:GetChildren() do
		p.CFrame = p.CFrame - (mn - lowest)
	end
	tpl.WorldPivot = CFrame.new()
	if ((mx - mn) - (highest - lowest)).Magnitude > 0.2 then
		table.insert(report, ("SIZE %%s is %%s, should be %%s"):format(name, tostring(mx - mn), tostring(highest - lowest)))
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
table.insert(report, ("LostSeaKit_%(kit)s: %%d models built clean, %%d in the kit"):format(built, #home(SS, "LostSeaKit"):GetChildren()))
return table.concat(report, "\\n")
'''

# things you sail or walk through: the cheap collision shape would close their openings
HOLLOW = {"DragonRibs", "DragonSkull", "RuinGate", "JungleFall", "ExplorerCamp", "SeaDinoSkeleton", "IceArch", "FrozenShip",
          "Temple", "CityGate", "Aqueduct", "GoldDome", "GhostShip", "SkullRock", "ChainArch", "BrokenPier", "GiantAnchor",
          "ThunderArch", "DragonGate", "MagmaFall", "DragonStatue", "BoneGiant", "ChainPillar",
          "CrashedSaucer", "StarFreighter", "EngineRing", "StarGate", "GalaxyFountain", "MysticGate"}

for kit in sys.argv[1:]:
    with open(os.path.join(models, f"LostSeaKit_{kit}_manifest.json")) as fh:
        man = json.load(fh)
    man = man.get("models", man)
    rows = []
    for name, m in man.items():
        parts = []
        for part, p in m["parts"].items():
            c = p["color"]
            if name in HOLLOW and p["fidelity"] == "Default":
                p["fidelity"] = "PreciseConvexDecomposition"
            parts.append("%s=%d,%d,%d,%s,%g,%d,%s,%d" % (part, c[0], c[1], c[2], p["material"], p["transparency"], p["collide"], p["fidelity"], p.get("smooth", False)))
        box = "|".join(",".join("%.3f" % v for v in m[k]) for k in ("bboxMin", "bboxMax"))
        rows.append(f"{name}|{box}|{';'.join(parts)}\n")
    out = os.path.join(models, f"LostSeaKit_{kit}_import.luau")
    with open(out, "w", newline="\n") as fh:
        fh.write(LUAU % {"kit": kit, "rows": "".join(rows)})
    print(kit, len(rows), "models", os.path.getsize(out), "bytes")
