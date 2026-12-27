-- Written by assets/blender/fish_batch7b.py (export). Puts the five rebuilt krakens and squid into the game.
-- Run in Studio (Edit) after inserting the uploaded FishBatch7b.glb as ServerStorage.FishBatch7bImport.
-- Every fish found there replaces the template of the same name in ReplicatedStorage.FishModels; the old
-- template moves to ServerStorage.FishModelsOld (nothing is deleted). A fish with a missing or misshapen
-- part is reported and left alone, so the script can be run again; a partial upload is fine too.
local KEEP_OLD_VIEW = false -- false = use the View each model was designed for, when the old one differs
-- name = { View, number of parts, checksum of the part names, { box size xyz, average part centre xyz,
-- average eye centre xyz (both from the middle of the box) }, part sizes in 1/100 stud, two base-36 digits each }
local FISH = {
	["Kraken"] = { "front", 43, 321961, { 4.58,3.64,3.61,-0.01,-0.81,-0.34,-0.08,-0.26,-0.68 }, "1u2b2g1e1e2t1f0v2c0q1y170o1s0r1s2a2d141k2o170z2b0o1t170m1q0s2s2e1n361h14240p0u1c240n111r0k2s2f1n361g14250t0v1d250m131p0m28282c271j2c0x1y0z28292c271l2c0z1z10863l206s474e3l1e103k1a0k3j170i3l1a0l3c0n0b545842a94i2q5a6c783c3e0t399c1e2r2y0z7v4y612l0u0x2z12072c0y0k" },
	["Storm Kraken"] = { "front", 43, 547854, { 4.50,4.53,2.99,-0.00,-1.12,-0.19,-0.01,-0.64,-0.84 }, "1t291w1t1p1w1d0v1e111u1e0z280c1t291w1u1m1x1e0t1f0z1w1c0w2a0b2g27172l1j0w250y0r1j220k0y280b2g27172l1j0w250y0r1j220k0w290b1p28231m1k25101x1c0y29091p28231m1k25101x1c0x290a992j0x5i1n4y5x2h5f9r8k5h3c1c0y3c180j39110f3c170k2x0f074e503va88e2z4q2b1d9h9f4u2f0z0e370x0d" },
	["Star Kraken"] = { "front", 42, 144366, { 3.60,4.06,2.20,0.11,-0.48,0.11,0.07,0.10,-0.30 }, "2o1a1j272d0v1o1q0v1h1d0i181818261n1x2h0z131v0e11131c0i1i241b271h0u16140i1j261w192e130n1q101e0z0i2m201g1b310u0x2f0u1s1f0i1k1k1k2p1l2l2i1c1o2j1o0x181i0i101010221z1r0z2h1018140i8u82253j1h0v3g1d0g39170c3h1c0e310u0a837v3t6d845a7a79532x2g1g2q2w1n150c0737100b" },
	["Mirror Kraken"] = { "front", 42, 265329, { 3.81,4.69,3.81,0.00,-1.01,-0.08,0.00,-0.40,-0.73 }, "1l2c151p22132u1o1d122b1f121j1k181h2h152c1l13221p1d1o2u1f2b121k1j122h1h181l2c151p22132u1o1d122b1f121j1k181h2h152c1l13221p1d1o2u1f2b121k1j122h1h188t9w5g9v8o5m7s8o5c544x4f9e7e4p968p4u3d160w3c140h35100e3d110h2w0f065j7a4n5j7a4n4e574t4x57463y574f0s05052n0w05" },
	["Giant Squid"] = { "side", 37, 686916, { 2.84,3.14,5.12,0.02,-0.07,-0.70,0.00,-0.06,-1.00 }, "181u3k0i361y0v0z2k0o0k1f1n0w150w1o1a0w1o1a1n0w151m0w120v1k0z0v1k0z1m0w121m3d2o0m0v4t0w0w3a0l0i1w3i24243p1x1w3q1u1s3c1z1y3q130z2z2o4f3q3a4n2z2o4f3q3a4n372m2w2b2b2m433a2p4r4o0y1s0a0d3r16153a384j2x16413g1x3v2r24512g1e4v2n1b2t" },
}
local SS, RS = game:GetService("ServerStorage"), game:GetService("ReplicatedStorage")
local src = SS:FindFirstChild("FishBatch7bImport")
assert(src, "ServerStorage.FishBatch7bImport is missing")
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
		table.insert(out, ("%s: SKIPPED, %d parts here, %d expected%s (compare with FishBatch7b_manifest.json)"):format(name, #order, count, if #order == count then " but the names differ" else ""))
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
game:GetService("ChangeHistoryService"):SetWaypoint("Import fish batch 7b")
table.insert(out, 1, ("%d of %d fish replaced (the old ones are in ServerStorage.FishModelsOld)"):format(built, #names))
print(table.concat(out, "\n"))
return table.concat(out, "\n")
