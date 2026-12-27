-- Written by assets/voxel/mini/export_mini.py. Puts the mini-game models into the game. Run in Studio (Edit) after
-- inserting the uploaded VoxMini_NN.glb files anywhere under ServerStorage.VoxMiniImport.
-- Every complete model becomes ReplicatedStorage.MiniModels["<name>"]. Its pivot is the point described in
-- voxmini.py, front towards -Z. A part that moves (Jaw, FinL, Tail, Arm1, Seg1, Lid ...) is one MeshPart whose own pivot
-- (PivotOffset) is its joint: part:PivotTo(joint * CFrame.Angles(...)) turns it the right way.
-- A model with a missing or misshapen part is reported and left alone, so this can be run again. Put in front, when needed:
--   local PICTURE = "rbxassetid://..."   the picture all pixel models share; nil = the one of FishSkins.Normal, else the
--                                        one that came along with the file
--   local TURN = CFrame.Angles(...)      when the importer turned the meshes (the same as for the fish)
-- each part: { name of the mesh, name in the game, middle, size, turned round y (degrees), joint or nil }, in studs
local MODELS = {
--ROWS--
}
local TURN = TURN or CFrame.identity
local SS, RS = game:GetService("ServerStorage"), game:GetService("ReplicatedStorage")
local src = SS:FindFirstChild("VoxMiniImport")
assert(src, "ServerStorage.VoxMiniImport is missing")
local folder = RS:FindFirstChild("MiniModels")
if not folder then
	folder = Instance.new("Folder")
	folder.Name = "MiniModels"
	folder.Parent = RS
end
folder.Archivable = true -- (the stand-in makes one that is not saved)
local skins = RS:FindFirstChild("FishSkins")
local normal = skins and skins:FindFirstChild("Normal")

local found: { [string]: { [string]: MeshPart } } = {}
for _, d in src:GetDescendants() do
	if d:IsA("MeshPart") then
		local model, part = d.Name:match("^(.-)%-%-(.+)$")
		if model then
			found[model] = found[model] or {}
			found[model][part] = d
		end
	end
end

local function longest(v: Vector3): number
	return math.max(v.X, v.Y, v.Z)
end

local done, bad = 0, {}
for name, want in MODELS do
	local parts = found[name]
	if not parts then
		table.insert(bad, `{name}: not found (file {want.file})`)
		continue
	end
	-- every part must have the shape it left the tool with; the scale of the import does not matter
	local scale, wrong
	for _, w in ipairs(want) do
		local p = parts[w[1]]
		if not p then
			wrong = `{w[1]} is missing`
			break
		end
		local s = longest(p.Size) / longest(w[4])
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
	for _, w in ipairs(want) do
		local from = parts[w[1]]
		local p = from:Clone()
		for _, c in p:GetChildren() do
			c:Destroy()
		end
		p.Name = w[2]
		p.Anchored = true
		p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
		p.Massless = true
		p.Size = w[4]
		local turn = CFrame.Angles(0, math.rad(w[5]), 0)
		p.CFrame = CFrame.new(w[3]) * turn * from.CFrame.Rotation * TURN
		if w[6] then
			p.PivotOffset = p.CFrame:ToObjectSpace(CFrame.new(w[6]) * turn)
		end
		local glow = w[1]:find("__n", 1, true) ~= nil
		p.Material = if glow then Enum.Material.Neon else Enum.Material.SmoothPlastic
		p.Color = Color3.fromHex(w[1]:match("__c(%x%x%x%x%x%x)") or "ffffff")
		local clear = w[1]:match("__t(%d+)")
		p.Transparency = if clear then tonumber(clear) / 100 else 0
		if glow then
			p.TextureID = ""
		elseif PICTURE then
			p.TextureID = PICTURE
		elseif normal then
			p.TextureContent = normal.TextureContent
		end
		p.Parent = model
	end
	model.WorldPivot = CFrame.identity
	local had = folder:FindFirstChild(name)
	if had then
		had:Destroy() -- an earlier run of this script (or the stand-in) made it
	end
	model.Parent = folder
	done += 1
end
table.sort(bad)
return `{done} models in, {#bad} not:\n{table.concat(bad, "\n")}`
