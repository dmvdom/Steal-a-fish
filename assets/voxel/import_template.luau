-- Written by assets/voxel/export_all.py. Puts the pixel fish into the game. Run in Studio (Edit) after inserting the
-- uploaded VoxFish_NN.glb files anywhere under ServerStorage.VoxFishImport.
-- Every complete fish replaces the template of the same name in ReplicatedStorage.FishModels; the old one moves to
-- ServerStorage.FishModelsSmooth (nothing is deleted). A fish with a missing or misshapen part is reported and left
-- alone, so this can be run again. PICTURE = the one image all fish share ("rbxassetid://..."), nil = the one that came along.
-- each piece: { name, middle x y z, size x y z }, y up, nose towards -z
local FISH = {
--ROWS--
}
local SS, RS = game:GetService("ServerStorage"), game:GetService("ReplicatedStorage")
local src = SS:FindFirstChild("VoxFishImport")
assert(src, "ServerStorage.VoxFishImport is missing")
local folder = RS:FindFirstChild("FishModels")
assert(folder, "ReplicatedStorage.FishModels is missing")
local old = SS:FindFirstChild("FishModelsSmooth")
if not old then
	old = Instance.new("Folder")
	old.Name = "FishModelsSmooth"
	old.Parent = SS
end

local found: { [string]: { [string]: MeshPart } } = {}
for _, d in src:GetDescendants() do
	if d:IsA("MeshPart") then
		local fish, piece = d.Name:match("^(.-)%-%-(.+)$")
		if fish then
			found[fish] = found[fish] or {}
			found[fish][piece] = d
		end
	end
end

local done, bad = 0, {}
for name, want in FISH do
	local parts = found[name]
	if not parts then
		table.insert(bad, `{name}: not found (file {want.file})`)
		continue
	end
	-- the size of the first piece gives the scale of the import; every piece must agree
	local scale, wrong
	for _, w in ipairs(want) do
		local p = parts[w[1]]
		if not p then
			wrong = `{w[1]} is missing`
			break
		end
		local big = math.max(w[5], w[6], w[7])
		local s = math.max(p.Size.X, p.Size.Y, p.Size.Z) / big
		scale = scale or s
		if math.abs(s / scale - 1) > 0.03 then
			wrong = `{w[1]} has the wrong size`
			break
		end
	end
	if wrong then
		table.insert(bad, `{name}: {wrong}`)
		continue
	end
	local model = Instance.new("Model")
	model.Name = name
	model:SetAttribute("View", want.view)
	model:SetAttribute("Pixel", true)
	local had = folder:FindFirstChild(name)
	model:SetAttribute("BaseSize", had and had:GetAttribute("BaseSize") or 7)
	for _, w in ipairs(want) do
		local p = parts[w[1]]:Clone()
		p.Name = w[1]
		p.Anchored = true
		p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
		-- the places come from this list, so it does not matter how the importer turned or moved things: only that
		-- a piece itself may arrive turned by 180 degrees, which its own CFrame tells
		p.CFrame = CFrame.new(Vector3.new(w[2], w[3], w[4]) * scale) * parts[w[1]].CFrame.Rotation * TURN
		p.Material = if w[1]:find("__n", 1, true) then Enum.Material.Neon else Enum.Material.SmoothPlastic
		local clear = w[1]:match("__t(%d+)")
		p.Transparency = if clear then tonumber(clear) / 100 else 0
		p.Color = Color3.fromHex(w[1]:match("__c(%x%x%x%x%x%x)") or "ffffff")
		if w[1]:find("__n", 1, true) then
			p.TextureID = ""
		elseif PICTURE then
			p.TextureID = PICTURE
		end
		for _, c in p:GetChildren() do
			c:Destroy()
		end
		p.Parent = model
	end
	if had then
		local there = old:FindFirstChild(name)
		if there then
			had:Destroy() -- an earlier run of this script made it; the first model is already kept
		else
			had.Parent = old
		end
	end
	model.Parent = folder
	done += 1
end
table.sort(bad)
return `{done} fish in, {#bad} not:\n{table.concat(bad, "\n")}`
