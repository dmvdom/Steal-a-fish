-- Written by assets/blender/fish_batch7c.py (export). Puts the 5 rebuilt star fish into the game.
-- Run in Studio (Edit) after inserting the uploaded FishBatch7c.glb as ServerStorage.FishBatch7cImport.
-- Every fish found there replaces the template of the same name in ReplicatedStorage.FishModels; the old
-- template moves to ServerStorage.FishModelsOld (nothing is deleted). A fish with a missing or misshapen
-- part is reported and left alone, so the script can be run again; a partial upload is fine too.
local KEEP_OLD_VIEW = true -- false = use the View each model was designed for, when the old one differs
-- name = { View, number of parts, checksum of the part names, { box size xyz, average part centre xyz,
-- average eye centre xyz (both from the middle of the box) }, part sizes in 1/100 stud, two base-36 digits each }
local FISH = {
	["Crystal Whale"] = { "side", 43, 616068, { 3.85,2.88,4.79,0.00,-0.45,-0.47,0.00,-0.54,-1.71 }, "3y4r4p404o7t4t4i5n4t6l5n4a1h1f4f13124f0w0z4b171i4g0y0s421l3g4g1k3e421l3g4g1k3e451j1i3o2s5a3p1h57413v5a4c2v2x2c2i5a452v5a3r10204g0o0n353d47351m3l3m44223q2h3k0u1j023s273l2r2g232h1c1z35311s2y1x1x2y1y1y1u1u1q1m0y1y24201l1y1d1w1y151w101d1w0y1a1q6f2q3w5j2h3c13131p" },
	["Galaxy Whale"] = { "side", 45, 821485, { 4.67,2.82,4.47,0.00,-0.41,0.10,0.00,-0.60,-1.29 }, "4e1g1e4i13114j0x0w4f161f4k0q0m5a0z4e5c0x3f5a0z4e5c0x3f3z2n5r3q265n472232180y134c3f5745273b4429301617160h1z6iaw797f3z404m07244m3t0n254j0o0n392b2g3e1l2o3h262e3b1s1a3m3g2z071q2c2o1s2a2i1j2d2p1g25291b1c2k2b1x071b0u1n1u1l1m1p1w1q1c0d1d0n171q270x07130c0z1y210x1u1m72330t722f0k" },
	["Sunken Sun Turtle"] = { "side", 44, 509412, { 4.53,3.12,4.76,-0.00,-0.65,-0.36,0.00,-0.26,-1.83 }, "331d1a34110w340y0t35141b340o0k2a0z230j0u1u240s1b1i0h0x240s2h240p11170e192a0z230j0u1u240s1b1i0h0x240s2h240p11170e191p0o2h1p0k231p0o2h1p0k232l1x3a271319542nap3g0o2b5p2o9g5f1t1u5h4n7j5w2la53334356b6l946b74cg4p6rab0h4l864n4q675k259n601s9v2k0y252f2j42251q32340k0h12121v" },
	["Saturn Turtle"] = { "side", 45, 233721, { 4.20,2.10,4.35,0.01,-0.36,-0.18,0.00,-0.28,-1.70 }, "3o1t1o3p1d153q12113p1j1n3o0x0p1y0u1p1w0m0z100a0s1v0n1y1v0j0q110b0u1y0u1p1w0m0z100a0s1v0n1y1v0j0q110b0u1k0m281k0i1u1k0m281k0i1u2w263q2v113r8z3y9d0q0r0q0v0w0v5l0oa732162y50334u4v3k4w50281b4r4d4t52394x640q7oa13l9z963a949w3l9o9f3e9d5i2z9i5y29bi311a1z2b223m22132o3p0u0p10101q" },
	["Sea Unicorn"] = { "side", 44, 413826, { 1.73,3.74,6.09,0.00,-0.18,-0.39,0.00,0.77,-1.61 }, "1w5o6n1l233o1w3g6i1v5h5z1m1j4b1w6s5i251816290x0v2a0s0r2818192a0g0n061l2c051922121f1l0m231o121f1l0m231o2a7q4p22452r2e7ma80u6a4114161q0r0t0r0l2a0z062v14141b1i0r0s0s0l2915062t1q190o112a0j0i2a2g2d2h2j2a2325232229241o21241j1s1p181r1x151v1z0t1o1m03565d0p0y0y0f2z320e555c" },
}
local SS, RS = game:GetService("ServerStorage"), game:GetService("ReplicatedStorage")
local src = SS:FindFirstChild("FishBatch7cImport")
assert(src, "ServerStorage.FishBatch7cImport is missing")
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
		table.insert(out, ("%s: SKIPPED, %d parts here, %d expected%s (compare with FishBatch7c_manifest.json)"):format(name, #order, count, if #order == count then " but the names differ" else ""))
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
game:GetService("ChangeHistoryService"):SetWaypoint("Import fish batch 7c")
table.insert(out, 1, ("%d of %d fish replaced (the old ones are in ServerStorage.FishModelsOld)"):format(built, #names))
print(table.concat(out, "\n"))
return table.concat(out, "\n")
