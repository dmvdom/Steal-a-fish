-- Written by assets/blender/fish_batch7d.py (export). Puts the five made-over stars into the game.
-- Run in Studio (Edit) after inserting the uploaded FishBatch7d.glb as ServerStorage.FishBatch7dImport.
-- Every fish found there replaces the template of the same name in ReplicatedStorage.FishModels; the old
-- template moves to ServerStorage.FishModelsOld (nothing is deleted). A fish with a missing or misshapen
-- part is reported and left alone, so the script can be run again; a partial upload is fine too.
local KEEP_OLD_VIEW = true -- false = use the View each model was designed for, when the old one differs
-- name = { View, number of parts, checksum of the part names, { box size xyz, average part centre xyz,
-- average eye centre xyz (both from the middle of the box) }, part sizes in 1/100 stud, two base-36 digits each }
local FISH = {
	["Eye of the Void"] = { "front", 42, 616842, { 4.08,4.44,3.90,-0.08,-0.46,-0.31,-0.05,-0.17,-1.46 }, "26282d1y132a0p1z20272d2r1f272s101p2j1o2o2w1g2c301f1b2q212i2s182c2w111j2m29222g162d2d170o212126271s19210w0y1p281t281c1v1z130t1na7b98t5i5i2l2j2j0o1x2g0l2t2t0c1l1l0f2p2p0q30310g3p3p091v1z082n2m0p5j3b146l6l5q5s5u5b6h695n7z7e2rbcbc4p9o980u8z8o0d0q0s0e8c8k0c" },
	["The Dreamer"] = { "front", 45, 994364, { 5.66,4.89,2.70,0.03,-0.22,-0.24,-0.00,0.77,-1.18 }, "8t2f0m1i1t0k1f1u0w2a1v0a1i1t0p1f1u132a1v0h1r3h152a3j0u1r3h112a3j0o4d5p2w3h0o0u2p140l2q0o0l3g0o0ic57j3fdv4f2n5l283wbp1n291z0y25bu300fchb62p4f413d0g0e0f0m05042o0a0a2g2v260v0v081z2n1s0r1g0i4x2a235r2e1b3p66204y8j2f6ubh4d4k8t2j6xbb463m6i1k3p66204y8j2f6ubh4d4k8t2j6xbb463m6i1k" },
	["Abyssal Titan"] = { "side", 43, 819186, { 3.59,5.65,5.74,-0.00,0.46,-0.54,0.00,0.59,-1.58 }, "671l1j681f1c681b196914116a0r0m6a0x0z2i1s2v2i1s2v2r1i322r1i325p5z4p2748447h4a206c6h4i6f563w3x231j5w2a1r482h1t4b4e3027240j3j3e0v680z0a5g5q2s663n1i5p462p5z8n2s4y56354y361556451e4y7q2a494g2z111c0u451y0p3k5v1w343a2o0t0x0p2t1h0p243t1y1s222u0k7d3a0k04030w5s2z6e4t2y" },
	["Thousand-Eye Angler"] = { "side", 40, 32157, { 2.89,3.05,4.85,-0.01,-0.15,-0.44,-0.03,-0.11,-1.03 }, "5j251t5k1r165j1n1365405t5j1e110a272705241l1a21131a2113162h14162h145j455n5c1w4f6448615w3d5d4i3w5f573u5k5t334n5e3h5v5z4f605q2r2k0i270q0i1l2t1z2y311m1n1o171a0l0n0s0e0q0s0b5d5b3p13231367445w3t3t2d3d1c1p2q281s2e1e1r1g191w1a0r1i0a38230443245g2i23" },
	["Mirror Manta"] = { "top", 45, 286196, { 4.70,0.70,5.35,0.00,0.05,-1.11,0.00,0.03,-1.87 }, "1q0f3z2u11122v0q0r2u0g0d2v0i0r2i125b2c0i5b1d0j2f0z051d2u0o281408062u0s0u0u0i471i0t471g0y6g1z0m4v1w0p4f1z0o4v2b0w501f0l281z0q492u0q3u1z0q492r0w4g1w0j2i1z0t2z2d0p231z0n2z240u382c0k1a1z0m4v1w0p4f1z0o4v2b0w501f0l281z0q492u0q3u1z0q492r0w4g1w0j2i1z0t2z2d0p231z0n2z240u382c0k1a" },
}
local SS, RS = game:GetService("ServerStorage"), game:GetService("ReplicatedStorage")
local src = SS:FindFirstChild("FishBatch7dImport")
assert(src, "ServerStorage.FishBatch7dImport is missing")
local folder = RS:FindFirstChild("FishModels")
assert(folder, "ReplicatedStorage.FishModels is missing")

-- how much room a box takes along the axes of `cf`'s parent space
local function reach(cf: CFrame, size: Vector3): Vector3
	local x, y, z = cf.RightVector * size.X, cf.UpVector * size.Y, cf.LookVector * size.Z
	return Vector3.new(math.abs(x.X) + math.abs(y.X) + math.abs(z.X), math.abs(x.Y) + math.abs(y.Y) + math.abs(z.Y), math.abs(x.Z) + math.abs(y.Z) + math.abs(z.Z))
end

local function boxOf(items: { { cf: CFrame, size: Vector3 } }): (Vector3, Vector3)
	local lo, hi = Vector3.one * math.huge, Vector3.one * -math.huge
	for _, it in items do
		local h = reach(it.cf, it.size) / 2
		lo, hi = lo:Min(it.cf.Position - h), hi:Max(it.cf.Position + h)
	end
	return lo, hi
end

-- parts by fish; the importer sometimes adds a number to a repeated name, so only the known form counts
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

local out, built, skipped = {}, 0, {}
local names = {}
for name in FISH do
	table.insert(names, name)
end
table.sort(names)
for _, name in names do
	local want = FISH[name]
	local view, count, sum, box, code = want[1], want[2], want[3], want[4], want[5]
	local parts = found[name]
	if not parts then
		table.insert(skipped, name)
		continue
	end
	local bad = {}
	local order = {}
	for piece in parts do
		table.insert(order, piece)
	end
	table.sort(order)
	local total, all = 0, table.concat(order, "|")
	for i = 1, #all do
		total = (total * 31 + all:byte(i)) % 1000003
	end
	if #order ~= count or total ~= sum then
		table.insert(out, ("%s: SKIPPED, %d parts here, %d expected%s (compare with FishBatch7d_manifest.json)"):format(name, #order, count, if #order == count then " but the names differ" else ""))
		continue
	end

	-- Work out how the importer placed this fish: its size, and whether it was turned half round.
	local items = {}
	local mid, eye, eyes = Vector3.zero, Vector3.zero, 0
	for i, piece in order do
		local p = parts[piece]
		items[i] = { cf = p.CFrame, size = p.Size }
		mid += p.Position / count
		if piece:match("^Eye") then
			eye += p.Position
			eyes += 1
		end
	end
	local lo, hi = boxOf(items)
	local centre, size = (lo + hi) / 2, hi - lo
	local wantBox = Vector3.new(box[1], box[2], box[3])
	local scale = size.Magnitude / wantBox.Magnitude
	mid = (mid - centre) / scale
	eye = (eye / math.max(eyes, 1) - centre) / scale
	local wantMid, wantEye = Vector3.new(box[4], box[5], box[6]), Vector3.new(box[7], box[8], box[9])
	local place, best = CFrame.new(centre), math.huge
	for _, turn in { 0, math.pi } do
		local r = CFrame.Angles(0, turn, 0)
		local miss = (r * wantMid - mid).Magnitude + (r * wantEye - eye).Magnitude
		if miss < best then
			best, place = miss, CFrame.new(centre) * r
		end
	end
	if best > 0.12 then
		table.insert(bad, ("the parts are not where they should be (off by %.2f)"):format(best))
	end

	local model = Instance.new("Model")
	model.Name = name
	local inverse = place:Inverse()
	local worst = 0
	local built_items = {}
	for i, piece in order do
		local p = parts[piece]
		local np = p:Clone()
		np:ClearAllChildren()
		np.Name = piece
		local rel = inverse * p.CFrame
		np.CFrame = rel.Rotation + rel.Position / scale
		np.Size = p.Size / scale
		local got = reach(np.CFrame, np.Size)
		local axes = { got.X, got.Y, got.Z }
		for a = 1, 3 do
			local at = (i - 1) * 6 + (a - 1) * 2 + 1
			local need = (tonumber(code:sub(at, at + 1), 36) :: number) / 100
			local off = math.abs(axes[a] - need)
			if need >= 0.5 then
				worst = math.max(worst, off / need) -- (the list is rounded to 1/100, too coarse for tiny parts)
			end
			if off > math.max(need * 0.02, 0.012) and not (need < 0.06 and axes[a] < 0.07) then
				table.insert(bad, ("%s is %.2f along %s, should be %.2f"):format(piece, axes[a], ("XYZ"):sub(a, a), need))
			end
		end
		np.Color = Color3.fromHex(piece:match("__c(%x%x%x%x%x%x)") :: string)
		np.Material = if piece:find("__n", 1, true) then Enum.Material.Neon elseif piece:find("__g", 1, true) then Enum.Material.Glass else Enum.Material.SmoothPlastic
		np.Transparency = (tonumber(piece:match("__t(%d+)$")) or 0) / 100 -- (__tNN = see-through plastic)
		np.TextureID = ""
		np.Anchored = true
		np.CanCollide, np.CanQuery, np.CanTouch, np.Massless, np.CastShadow = false, false, false, true, false
		pcall(function()
			np.CollisionFidelity = Enum.CollisionFidelity.Box
		end)
		np.Parent = model
		table.insert(built_items, { cf = np.CFrame, size = np.Size })
	end
	-- the nose has to point toward -Z
	local a, b = boxOf(built_items)
	local z, n = 0, 0
	for _, p in model:GetChildren() do
		if p.Name:match("^Eye") then
			z += (p :: BasePart).Position.Z - (a.Z + b.Z) / 2
			n += 1
		end
	end
	z /= math.max(n, 1)
	if n == 0 or z > 0 then
		table.insert(bad, ("it looks the wrong way (eyes at z %.2f)"):format(z))
	end
	if #bad > 0 then
		model:Destroy()
		table.insert(out, ("%s: SKIPPED, %d problems: %s"):format(name, #bad, table.concat(bad, "; ", 1, math.min(#bad, 4))))
		continue
	end

	local was = folder:FindFirstChild(name)
	local note = ""
	model.WorldPivot = CFrame.new()
	if was then
		for k, v in was:GetAttributes() do
			model:SetAttribute(k, v)
		end
		local had = was:GetAttribute("View")
		if had and had ~= view then
			note = (", View was %s, the model was made for %s"):format(tostring(had), view)
		end
		view = if KEEP_OLD_VIEW and had then had else view
	else
		note = ", there was no old template"
	end
	model:SetAttribute("View", view)
	model:SetAttribute("BaseSize", 6)
	if was then
		local old = SS:FindFirstChild("FishModelsOld") or Instance.new("Folder")
		old.Name = "FishModelsOld"
		old.Parent = SS
		local n2 = 2
		if old:FindFirstChild(name) then -- a second run: the original is already kept under its own name
			while old:FindFirstChild(name .. " " .. n2) do
				n2 += 1
			end
			was.Name = name .. " " .. n2
		end
		was.Parent = old
	end
	model.Parent = folder
	built += 1
	table.insert(out, ("%s: ok, %d parts, sizes within %.1f%%, View %s%s%s"):format(name, count, worst * 100, view, if math.abs(scale - 1) > 0.01 then (", import was scaled %.3f"):format(scale) else "", note))
end
if #skipped > 0 then
	table.insert(out, "Not in this upload: " .. table.concat(skipped, ", "))
end
game:GetService("ChangeHistoryService"):SetWaypoint("Import fish batch 7d")
table.insert(out, 1, ("%d of %d fish replaced (the old ones are in ServerStorage.FishModelsOld)"):format(built, #names))
print(table.concat(out, "\n"))
return table.concat(out, "\n")
