-- Builds the guardian templates from an uploaded Mobs_<Family>.glb. Run in Studio (Edit) after putting the
-- uploaded model at ServerStorage.MobsImport, with FAMILY's manifest (assets/models/Mobs_<Family>.json)
-- pasted in as MANIFEST (a JSON string). Replaced templates move to ServerStorage.MobModelsOld.
local HttpService = game:GetService("HttpService")
local SS, RS = game:GetService("ServerStorage"), game:GetService("ReplicatedStorage")
local MANIFEST = [==[__MANIFEST__]==]
local man = HttpService:JSONDecode(MANIFEST)
local src = SS:FindFirstChild("MobsImport")
assert(src, "ServerStorage.MobsImport is missing")
local folder = RS:FindFirstChild("MobModels") or Instance.new("Folder")
folder.Name = "MobModels"
folder.Parent = RS
local old = SS:FindFirstChild("MobModelsOld") or Instance.new("Folder")
old.Name = "MobModelsOld"
old.Parent = SS

local found = {}
for _, d in src:GetDescendants() do
	if d:IsA("MeshPart") then
		local mob, box = d.Name:match("^(.-)__(.+)$")
		if mob then
			found[mob] = found[mob] or {}
			found[mob][box] = d
		end
	end
end
local out, built = {}, 0
for name, info in man do
	local parts = found[name]
	if not parts then
		table.insert(out, "MISSING " .. name)
		continue
	end
	local model = Instance.new("Model")
	model.Name = name
	local bad = 0
	for box, b in info.boxes do
		local p = parts[box]
		if not p then
			table.insert(out, "NO BOX " .. name .. "." .. box)
			bad += 1
			continue
		end
		local np = p:Clone()
		np.Name = box
		for _, c in np:GetChildren() do
			if not c:IsA("SurfaceAppearance") then
				c:Destroy()
			end
		end
		local want = Vector3.new(b.size[1], b.size[2], b.size[3])
		if (np.Size - want).Magnitude > 0.06 then
			table.insert(out, ("SIZE %s.%s is %s, should be %s"):format(name, box, tostring(np.Size), tostring(want)))
			bad += 1
		end
		-- the importer hands meshes over turned half round
		np.CFrame = CFrame.new(b.at[1], b.at[2], b.at[3]) * CFrame.Angles(0, math.pi, 0)
		np.Anchored = true
		np.CanCollide, np.CanQuery, np.CanTouch, np.Massless = false, false, false, true
		np.Color = Color3.new(1, 1, 1)
		np.Material = Enum.Material.SmoothPlastic
		pcall(function()
			np.CollisionFidelity = Enum.CollisionFidelity.Box
		end)
		if np.TextureID == "" and not np:FindFirstChildOfClass("SurfaceAppearance") then
			table.insert(out, "NO SKIN " .. name .. "." .. box)
		end
		np.Parent = model
	end
	model.WorldPivot = CFrame.new()
	model:SetAttribute("Species", info.species)
	local was = folder:FindFirstChild(name)
	if was then
		was.Parent = old
	end
	model.Parent = folder
	if bad == 0 then
		built += 1
	end
end
game:GetService("ChangeHistoryService"):SetWaypoint("Import guardian models")
table.insert(out, ("%d templates built clean"):format(built))
return table.concat(out, "\n")
