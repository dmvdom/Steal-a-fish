-- Written by assets/voxel/export_eggs.py. Puts the pixel eggs into the game. Run in Studio (Edit) after inserting the
-- uploaded VoxEgg_NN.glb files anywhere under ServerStorage.VoxEggImport.
-- Every complete egg becomes the template ReplicatedStorage.EggModels["<set>_<rarity>"] that shared/ClamBuilder clones.
-- An egg with a missing or misshapen part is reported and left alone (the game then shows its old voxel look), so this
-- can be run again. Put in front, when needed:
--   local PICTURE = "rbxassetid://..."   the picture all pixel models share; nil = the one of FishSkins.Normal, else the
--                                        one that came along with the file
--   local TURN = CFrame.Angles(...)      when the importer turned the meshes (the same as for the fish)
-- each part: { name of the mesh, name in the game, piece of the broken egg or -1, middle x y z, size x y z, spin, hub, bob,
-- true = wears the golden / diamond skin like the shell }, in studs, y up, front towards -z
local EGGS = {
--ROWS--
}
local TURN = TURN or CFrame.identity
local SS, RS = game:GetService("ServerStorage"), game:GetService("ReplicatedStorage")
local src = SS:FindFirstChild("VoxEggImport")
assert(src, "ServerStorage.VoxEggImport is missing")
local folder = RS:FindFirstChild("EggModels")
if not folder then
	folder = Instance.new("Folder")
	folder.Name = "EggModels"
	folder.Parent = RS
end
folder.Archivable = true -- (the stand-in makes one that is not saved)
local skins = RS:FindFirstChild("FishSkins")
local normal = skins and skins:FindFirstChild("Normal")

local found: { [string]: { [string]: MeshPart } } = {}
for _, d in src:GetDescendants() do
	if d:IsA("MeshPart") then
		local egg, part = d.Name:match("^(.-)%-%-(.+)$")
		if egg then
			found[egg] = found[egg] or {}
			found[egg][part] = d
		end
	end
end

local done, bad = 0, {}
for name, want in EGGS do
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
		local s = math.max(p.Size.X, p.Size.Y, p.Size.Z) / math.max(w[7], w[8], w[9])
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
	local model, whole, broken = Instance.new("Model"), Instance.new("Model"), Instance.new("Model")
	model.Name, whole.Name, broken.Name = name, "Whole", "Broken"
	whole.Parent, broken.Parent = model, model
	model:SetAttribute("Fx", want.fx)
	if want.fxColor ~= "" then
		model:SetAttribute("FxColor", Color3.fromHex(want.fxColor))
	end
	if want.light ~= "" then
		model:SetAttribute("Light", Color3.fromHex(want.light))
	end
	model:SetAttribute("Leaks", want.leaks)
	broken:SetAttribute("Cracks", want.cracks)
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
		-- the places and sizes come from this list, so it does not matter where the importer put things or how big; only
		-- that a part may arrive turned by 180 degrees, which its own CFrame tells
		p.Size = Vector3.new(w[7], w[8], w[9])
		p.CFrame = CFrame.new(w[4], w[5], w[6]) * from.CFrame.Rotation * TURN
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
		p:SetAttribute("Pixel", true)
		if w[3] >= 0 then
			p:SetAttribute("Piece", w[3])
		end
		if w[13] then
			p:SetAttribute("Skin", true)
		end
		if w[10] and w[10].Magnitude > 0 then
			p:SetAttribute("Spin", w[10])
			p:SetAttribute("Hub", w[11])
			p:SetAttribute("Bob", w[12])
		end
		p.Parent = if w[3] >= 0 then broken else whole
	end
	model:SetAttribute("Parts", #want) -- (ClamBuilder waits till a joining player has all of them)
	local had = folder:FindFirstChild(name)
	if had then
		had:Destroy() -- an earlier run of this script (or the stand-in) made it
	end
	model.Parent = folder
	done += 1
end
table.sort(bad)
return `{done} eggs in, {#bad} not:\n{table.concat(bad, "\n")}`
