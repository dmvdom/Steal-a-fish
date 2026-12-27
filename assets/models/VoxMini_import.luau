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
	["Slam Shark"] = { file = 1, { "Body__c969FB8", "Body", Vector3.new(0, 1.6, -1.92), Vector3.new(6.72, 10.24, 14.08), 0 }, { "Jaw__cD6CED6", "Jaw", Vector3.new(0, -1.92, -4.64), Vector3.new(6.72, 3.2, 4.16), 0, Vector3.new(0, -0.7, -2.6) }, { "FinR__c4D82BA", "FinR", Vector3.new(4.8, -1.92, 0.48), Vector3.new(4.8, 2.56, 4.8), 0, Vector3.new(2.7, -1.1, -0.8) }, { "FinL__c4C81B9", "FinL", Vector3.new(-4.8, -1.92, 0.48), Vector3.new(4.8, 2.56, 4.8), 0, Vector3.new(-2.7, -1.1, -0.8) }, { "Tail__c5B8CC0", "Tail", Vector3.new(0, 0.8, 7.36), Vector3.new(2.24, 8, 4.48), 0, Vector3.new(0, 0.3, 5.2) } },
	["Mega Jaw"] = { file = 1, { "Body__c57647E", "Body", Vector3.new(0, 11.16, 4.32), Vector3.new(29.52, 46.8, 34.56), 0 }, { "Jaw__cC9A1A8", "Jaw", Vector3.new(0, 13.32, -15.12), Vector3.new(26.64, 28.08, 15.84), 0, Vector3.new(0, 1, -10) }, { "Mouth__cA96765", "Mouth", Vector3.new(0, 15.12, -0.72), Vector3.new(29.52, 38.88, 23.04), 0 } },
	["Golden Heart"] = { file = 1, { "Body__cFED45B", "Body", Vector3.new(0, 0.345, 0), Vector3.new(2.875, 2.76, 1.84), 0 }, { "Glow__cFF5577__n", "Glow", Vector3.new(0, 0.2875, 0), Vector3.new(1.725, 1.725, 1.84), 0 } },
	["Giant Pearl"] = { file = 1, { "Body__cE8D9C7", "Body", Vector3.new(0.0825, -0.2475, -0.33), Vector3.new(4.62, 4.455, 4.62), 0 } },
	["Thief Crab"] = { file = 1, { "Body__c7D6259", "Body", Vector3.new(0, 1.2, 0.4), Vector3.new(5, 5.2, 4.4), 0 }, { "ClawR__cEB5A33", "ClawR", Vector3.new(3.1, 0.8, -2), Vector3.new(2.4, 2.8, 2.8), 0, Vector3.new(2.1, -0.1, -0.9) }, { "Leg1__cC03622", "Leg1", Vector3.new(2.5, -1.2, -0.9), Vector3.new(2, 1.6, 1), 0, Vector3.new(1.8, -0.7, -0.7) }, { "Leg2__cC93B23", "Leg2", Vector3.new(2.6, -1.1, 0.4), Vector3.new(1.8, 1.8, 0.8), 0, Vector3.new(1.8, -0.7, 0.2) }, { "Leg3__cD34123", "Leg3", Vector3.new(2.5, -1.1, 1.6), Vector3.new(2, 1.8, 1.6), 0, Vector3.new(1.8, -0.7, 1.1) }, { "ClawL__cEB5B34", "ClawL", Vector3.new(-3, 0.7, -1.9), Vector3.new(2.2, 2.6, 2.6), 0, Vector3.new(-2.1, -0.1, -0.9) }, { "Leg4__cC23522", "Leg4", Vector3.new(-2.5, -1.2, -0.9), Vector3.new(2, 1.6, 1), 0, Vector3.new(-1.8, -0.7, -0.7) }, { "Leg5__cCE3E23", "Leg5", Vector3.new(-2.6, -1.1, 0.4), Vector3.new(1.8, 1.8, 0.8), 0, Vector3.new(-1.8, -0.7, 0.2) }, { "Leg6__cD34123", "Leg6", Vector3.new(-2.5, -1.1, 1.6), Vector3.new(2, 1.8, 1.6), 0, Vector3.new(-1.8, -0.7, 1.1) } },
	["Pearl Throne"] = { file = 1, { "Body__cC9A99B", "Body", Vector3.new(0, 4.8, 0), Vector3.new(15.3, 9.6, 10.8), 0 }, { "Glow__c77FFFF__n", "Glow", Vector3.new(0, 1.05, -3.6), Vector3.new(8.1, 0.9, 1.2), 0 } },
	["Ghost Galleon"] = { file = 1, { "Body__c4C6C67", "Body", Vector3.new(0, 21.2, -3.2), Vector3.new(23.2, 53.6, 62.4), 0 }, { "Clear__cBBFFEE__t35", "Clear", Vector3.new(0, -4.4, 3.6), Vector3.new(20, 2.4, 50.4), 0 }, { "Glow__c55FFCC__n", "Glow", Vector3.new(0, 10.4, -0.4), Vector3.new(13.6, 20.8, 56.8), 0 }, { "Sail1__cBBF6E5__t35", "Sail1", Vector3.new(0, 24.4, -16), Vector3.new(16.8, 18.4, 3.2), 0, Vector3.new(0, 25.8, -13.8) }, { "Sail2__cA6E1D2__t35", "Sail2", Vector3.new(0, 26.8, -1.2), Vector3.new(21.6, 26.4, 4), 0, Vector3.new(0, 27.8, 0.7) }, { "Sail3__cBCF7E6__t35", "Sail3", Vector3.new(0, 26.4, 13.6), Vector3.new(15.2, 14.4, 3.2), 0, Vector3.new(0, 27.3, 15.7) }, { "Flag__c305B51", "Flag", Vector3.new(0, 45.2, 6), Vector3.new(2.4, 4, 8.8), 0, Vector3.new(0, 45.2, 1.5) } },
	["Cursed Chest"] = { file = 1, { "Body__c908589", "Body", Vector3.new(0, 1.1, -0.2), Vector3.new(7, 2.2, 4), 0 }, { "Glow__c77FF55__n", "Glow", Vector3.new(0, 1.7, -0.3), Vector3.new(5, 2.2, 3.8), 0 }, { "Lid__c8E7C90", "Lid", Vector3.new(0, 3.3, 0.1), Vector3.new(5, 2.2, 3.8), 0, Vector3.new(0, 2.2, 1.6) } },
	["Treasure Chest"] = { file = 1, { "Body__cD0993F", "Body", Vector3.new(0, 1.5, -0.1), Vector3.new(6.2, 3, 3.8), 0 }, { "Lid__cC68C37", "Lid", Vector3.new(0, 3.1, -0.1), Vector3.new(5, 1.8, 3.8), 0, Vector3.new(0, 2.2, 1.6) } },
	["Gold Coin"] = { file = 1, { "Body__cF7C84C", "Body", Vector3.new(0, 0, 0), Vector3.new(2.5, 2.4, 0.4), 0 } },
	["Big Gem"] = { file = 1, { "Body__cF089B9", "Body", Vector3.new(0, -0.075, 0), Vector3.new(2.85, 2.85, 2.7), 0 } },
	["Queen Jelly"] = { file = 1, { "Body__cA170B9", "Body", Vector3.new(0, 4.34, 0), Vector3.new(26.66, 16.12, 26.04), 0 }, { "Clear__cFFCCEE__t45", "Clear", Vector3.new(0, -3.41, 0), Vector3.new(20.46, 6.82, 19.84), 0 }, { "Glow__c77FFFF__n", "Glow", Vector3.new(0, 5.27, 1.24), Vector3.new(24.18, 3.1, 21.08), 0 }, { "Crown__cFECF5B", "Crown", Vector3.new(0, 13.64, 0), Vector3.new(14.26, 8.68, 14.88), 0 }, { "Frill__cEDB6E9", "Frill", Vector3.new(-0.62, -4.03, 0.31), Vector3.new(6.82, 22.94, 8.06), 0 }, { "Arm1__cA982D5", "Arm1", Vector3.new(-3.2031, -11.16, -7.7329), Vector3.new(3.1, 27.28, 3.1), 22.5, Vector3.new(-3.1763, 0.5, -7.6682) }, { "Arm1__cA982D5", "Arm2", Vector3.new(-7.7329, -11.16, -3.2031), Vector3.new(3.1, 27.28, 3.1), 67.5, Vector3.new(-7.6682, 0.5, -3.1763) }, { "Arm1__cA982D5", "Arm3", Vector3.new(-7.7329, -11.16, 3.2031), Vector3.new(3.1, 27.28, 3.1), 112.5, Vector3.new(-7.6682, 0.5, 3.1763) }, { "Arm1__cA982D5", "Arm4", Vector3.new(-3.2031, -11.16, 7.7329), Vector3.new(3.1, 27.28, 3.1), 157.5, Vector3.new(-3.1763, 0.5, 7.6682) }, { "Arm1__cA982D5", "Arm5", Vector3.new(3.2031, -11.16, 7.7329), Vector3.new(3.1, 27.28, 3.1), 202.5, Vector3.new(3.1763, 0.5, 7.6682) }, { "Arm1__cA982D5", "Arm6", Vector3.new(7.7329, -11.16, 3.2031), Vector3.new(3.1, 27.28, 3.1), 247.5, Vector3.new(7.6682, 0.5, 3.1763) }, { "Arm1__cA982D5", "Arm7", Vector3.new(7.7329, -11.16, -3.2031), Vector3.new(3.1, 27.28, 3.1), 292.5, Vector3.new(7.6682, 0.5, -3.1763) }, { "Arm1__cA982D5", "Arm8", Vector3.new(3.2031, -11.16, -7.7329), Vector3.new(3.1, 27.28, 3.1), 337.5, Vector3.new(3.1763, 0.5, -7.6682) } },
	["Jelly Star"] = { file = 1, { "Body__cFA6EAE", "Body", Vector3.new(0, 0.105, 0), Vector3.new(2.625, 2.52, 1.05), 0 }, { "Glow__cFFEE66__n", "Glow", Vector3.new(0, 0.1575, 0), Vector3.new(3.045, 2.835, 0.84), 0 } },
	["Current Serpent"] = { file = 1, { "Head__c7BA6A7", "Head", Vector3.new(0, 2.025, -4.275), Vector3.new(13.05, 12.15, 19.35), 0, Vector3.new(0, 0, 0) }, { "Jaw__cC5DACE", "Jaw", Vector3.new(0, -2.025, -8.325), Vector3.new(9.45, 4.05, 9.45), 0, Vector3.new(0, -0.6, -3.6) }, { "FinR__c51B0C7", "FinR", Vector3.new(6.525, 1.575, 0.225), Vector3.new(5.4, 3.15, 6.75), 0, Vector3.new(4.2, 0.4, -2.3) }, { "FinL__c51B0C7", "FinL", Vector3.new(-6.525, 1.575, 0.225), Vector3.new(5.4, 3.15, 6.75), 0, Vector3.new(-4.2, 0.4, -2.3) }, { "Seg1__c61AAB6", "Seg1", Vector3.new(0, 1.35, 3.025), Vector3.new(9.45, 9.9, 9.45), 0, Vector3.new(0, 0, -0.6) }, { "Tail__c63AFBE", "Tail", Vector3.new(0, 0.45, 69.6), Vector3.new(6.75, 11.7, 20.7), 0, Vector3.new(0, 0, 60.2) }, { "Seg1__c61AAB6", "Seg2", Vector3.new(0, 1.35, 10.625), Vector3.new(9.45, 9.9, 9.45), 0, Vector3.new(0, 0, 7) }, { "Seg1__c61AAB6", "Seg3", Vector3.new(0, 1.35, 18.225), Vector3.new(9.45, 9.9, 9.45), 0, Vector3.new(0, 0, 14.6) }, { "Seg1__c61AAB6", "Seg4", Vector3.new(0, 1.35, 25.825), Vector3.new(9.45, 9.9, 9.45), 0, Vector3.new(0, 0, 22.2) }, { "Seg1__c61AAB6", "Seg5", Vector3.new(0, 1.35, 33.425), Vector3.new(9.45, 9.9, 9.45), 0, Vector3.new(0, 0, 29.8) }, { "Seg1__c61AAB6", "Seg6", Vector3.new(0, 1.35, 41.025), Vector3.new(9.45, 9.9, 9.45), 0, Vector3.new(0, 0, 37.4) }, { "Seg1__c61AAB6", "Seg7", Vector3.new(0, 1.35, 48.625), Vector3.new(9.45, 9.9, 9.45), 0, Vector3.new(0, 0, 45) }, { "Seg1__c61AAB6", "Seg8", Vector3.new(0, 1.35, 56.225), Vector3.new(9.45, 9.9, 9.45), 0, Vector3.new(0, 0, 52.6) } },
	["Boost Ring"] = { file = 1, { "Body__cB1B5AE", "Body", Vector3.new(0, 0, 0.36), Vector3.new(13.32, 13.68, 5.76), 0 }, { "Glow__c44EEFF__n", "Glow", Vector3.new(0, 0, 0), Vector3.new(10.44, 10.08, 1.44), 0 } },
	["Finish Arch"] = { file = 1, { "Body__cB59589", "Body", Vector3.new(0, 16.25, 0.25), Vector3.new(43.5, 32.5, 7.5), 0 }, { "Glow__cFFEE66__n", "Glow", Vector3.new(0, 27, 0), Vector3.new(37.5, 3, 3), 0 } },
	["Champion Cup"] = { file = 1, { "Body__cBCAF87", "Body", Vector3.new(0, 3.5525, 0), Vector3.new(5.075, 7.105, 4.93), 0 }, { "Glow__c44DDFF__n", "Glow", Vector3.new(0, 5.22, 0), Vector3.new(3.335, 0, 2.9), 0 }, { "Horses__cE2A037", "Horses", Vector3.new(0, 4.64, 0), Vector3.new(7.975, 4.64, 0.87), 0 }, { "Pearl__cF5E6F5", "Pearl", Vector3.new(0, 6.8875, 0), Vector3.new(1.885, 1.885, 2.03), 0 } },
	["Podium Statue"] = { file = 1, { "Body__cD7C797", "Body", Vector3.new(0, 5.625, 0), Vector3.new(11.75, 11.25, 7), 0 } },
	["Firework Shell"] = { file = 1, { "Body__cD7B68E", "Body", Vector3.new(0, 0.1725, 0), Vector3.new(2.415, 4.025, 2.3), 0 }, { "Glow__cFFEE66__n", "Glow", Vector3.new(-0.115, 0.115, 0), Vector3.new(0.575, 5.06, 0.69), 0 } },
	["Boss Crown"] = { file = 1, { "Body__cBC8D3F", "Body", Vector3.new(0, 0.5, -0.1), Vector3.new(6.6, 5, 7), 0 }, { "Glow__cFF3344__n", "Glow", Vector3.new(0, -0.7, 0), Vector3.new(6.6, 1, 7.6), 0 } },
	["Victory Horn"] = { file = 1, { "Body__cF6BB90", "Body", Vector3.new(0, 0.765, 0.17), Vector3.new(4.25, 4.25, 6.8), 0 }, { "Banner__c8E9DA3", "Banner", Vector3.new(0, -1.785, 0.17), Vector3.new(0.51, 2.89, 3.06), 0, Vector3.new(0, -0.7, 0) } },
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
