-- Written by assets/blender/fish_batch5a.py (export). Puts the 13 ancient fish of the Lost Sea into the game.
-- Run in Studio (Edit) after inserting the uploaded FishBatch5a_1.glb / _2.glb (or FishBatch5a.glb) under
-- ServerStorage.FishBatch5aImport (one model, or a folder with both).
-- Every fish found there replaces the template of the same name in ReplicatedStorage.FishModels; the old
-- template moves to ServerStorage.FishModelsOld (nothing is deleted). A fish with a missing or misshapen
-- part is reported and left alone, so the script can be run again; a partial upload is fine too.
local KEEP_OLD_VIEW = true -- false = use the View each model was designed for, when the old one differs
-- name = { View, number of parts, checksum of the part names, { box size xyz, average part centre xyz,
-- average eye centre xyz (both from the middle of the box) }, part sizes in 1/100 stud, two base-36 digits each }
local FISH = {
	["Amber Minnow"] = { "side", 25, 305493, { 1.46,1.56,2.30,0.00,0.06,-0.19,0.00,0.13,-0.90 }, "0t161f2n130z2n0s0m2l0h0b1a0b181a0b1826313x2j151113262b0u0a0a0s191u09161n0i2w5g05151k150v120x09071y0a0h2n0m0i1b1s0s090g0d050f0a0x180n0m0t0u08260y042w0y" },
	["Fern Guppy"] = { "side", 27, 578333, { 1.78,2.21,2.84,-0.00,0.01,-0.49,0.00,0.05,-1.17 }, "1i1k0u0g2j1c2r14122s0t0p2q0i0d061q26031r2o1g0t1p1d0y201g0t1p1d0y202n1s2j1y172j23120r0u0905210a0h2s0n0j1r1g0x1k100y19120t140p0t0w0u130s0j0r06502e065x3w0e380z0l593h" },
	["Snowflake Tetra"] = { "side", 25, 644364, { 1.42,1.88,2.93,0.00,-0.03,-0.50,0.00,0.05,-1.19 }, "2k16142l0v0q2j0j0e081j1e180918180918081j1e2e1x2s1o1h2t200s1d1v242r0q09051p0a0h2l0o0k1n23121e1b111j0l0o161e0w0z0v0v130b0m0t0z140p0m0s0e4c3r0s050j0a372u" },
	["Trilobite Pup"] = { "side", 40, 151983, { 1.84,1.36,2.73,0.00,-0.13,-0.22,0.00,0.17,-1.22 }, "2c0z0n2a0t0c1z0n0e3a1t2x2x2k2j1j0w0u3k25345427180n0p0a0r0s0n0o150x0r0s0n0o150x0r0s0n0o150x0r0s0n0o150x0r0s0n0o150x0r0s0n0o150x1b0a0d0i0s0k2t2k0p260l090l0f0d371c132g1p0x441m0t2t1713261i0x3n1i0t2g13131w1b0x361e0t230z121m140x2p1a0t1r14140k2119" },
	["Penguin Puffer"] = { "side", 27, 907275, { 2.58,2.16,2.34,-0.22,-0.11,-0.27,0.00,0.18,-0.89 }, "0u160h2z140s2y0v0g2n0i051o0t111o0s111o0t111o0s114o4o3x32170t3k4127300h135b154z5b144x0q090g3f0k0d2u0o0c140n0x585f2i1g1d1i0922120t100x0k1f2g0k1k1m0r0q0y0k12240k161i" },
	["Baby Ammonite"] = { "side", 32, 793740, { 1.46,2.16,2.57,0.03,-0.22,-0.39,0.02,-0.03,-0.66 }, "100s0z0y0m0j0s0m1a0p0x0r0p0l100m0r0m120t12100n0j11120o0y0h0o0q110j0l0k0u0t1c0k0o0o110z0z0n0w0h0n201b272f140x2g0v0k2a0i092h2a2r0l0l0k2n4r4l2d4r3w1b232r19282o0r1k180p1g1j2j130h0i06031x0b082e0n0g" },
	["Icicle Seahorse"] = { "side", 45, 4370, { 1.19,3.66,1.90,0.00,-0.33,0.09,0.00,0.62,-0.12 }, "1p1j1r2l2l232o1e1c2p110w2p0k0l0z19130z19132d2b441o1i442223380i0k091q0b0d2p0s0p0x1e261p191p1g0l0h1d1y161c0q13221h211s0r1d1f2q1f1c0q132a1h291z191l1g331m1c0q13251k241v1p191g2y1m1c0q131r1k1h1i1i0y1e2a1b1c0q131b1e1814140p1c1m101c0q130v1c170r0s0s0o0v1m0k0e110h14120f0r0l0z0u0o" },
	["Fossil Coelacanth"] = { "side", 32, 43512, { 1.82,1.91,3.54,-0.00,-0.12,-0.45,0.00,0.03,-1.39 }, "311716310w0s300k0e1c12181m1b1i1c12181m1b1i2t2931251c310a1w1z2l2f1z2d0c12310n0k2g271f2o350r231f1e0y2p0o0y2t0r2u3a1928200j2m301f1w190i2q2d162c1e1f2b2r1c2c1x150j4w1s1u261a1v1h141c1n1l1e392x0h3j2k" },
	["Glacier Axolotl"] = { "side", 44, 145647, { 2.55,1.65,3.23,-0.00,-0.18,-0.18,0.00,-0.01,-1.32 }, "6u311l6e3o0r733c1e38100u380r0j330g083e1h2s3a0u2s1t0f0r1e1d130t0c0n17160p0r0b0m1e1d130t0c0n17160p0r0b0m2m0e0t3c0c0f360m0f261q1i1v0j171v1w191v1y18261h1f1v0x1f1x251a1u2717221e1c1s0v1d1g1p151g1t151m15171e0p160n2f180z1e0y110u150w0i140f201f030e0h0m0k150j0h10061t1w030i0z" },
	["Frost Dragonet"] = { "side", 41, 991538, { 3.11,2.27,3.83,0.04,-0.15,0.22,0.00,0.12,-0.65 }, "4x3m2o3y1v1t3z1c173y0u0m3y4c3a3y4s313y4c3a3y4s313n283n35183n4s2i1h1705072r3r191o1k0x290j25390d0g0t081k3y0x0u241x1z1s1i140g0o1a322h1x241x1v2x2q2l2i1u1x241e280g0x0w2r261p1u181q2j2q0w1k1j1n1b1a1f0d0u0s0y17170t1810090k0b0n1d0i0j190c1f1c1d1u1x1v2r0l1c" },
	["Poseidon's Koi"] = { "side", 44, 271018, { 2.71,2.42,4.16,0.00,0.09,-0.63,0.00,0.08,-1.73 }, "3x2s1t3h1d1a3i110t3e0n0f1y0f1w2p0d271y0f1w2p0d273c2r2u2n1e2w393k0n3f3p0t1h0e0m3m150n0w09044c3g1w3g0r0m342p1p2l1k1j091c1v1t1f0t131a0t05152a2w2i1o2e1j1g091k1t1t1f1k2l1e1n05151o2m2b1g261f1h2m4j1q281m1d2f1d1d05160w1v1i191k121b1i1f0v0n0y0h18171j110q13073n1q0r0q0o174t4f" },
	["Skeleton Leviathan"] = { "side", 45, 440913, { 2.85,3.32,6.56,0.00,-0.11,-0.57,0.00,0.73,-2.13 }, "472j340e21453p1l1i3r140y3o0q0h2o1a2d2x1j2n2o1a2d2x1j2n3g2b5c38224e0v0e0j4x2y6f191e463m0k0h0c0i172f292e121n1d0e0m1k322p2y1u1v2q0f0j1v3q3d321y25390g191o3x4f36283r2s0f1u0o3q3j36203i250e1p0k3d2u2k1v321j0d0v1c2q252g1w1y230b0e1b272124121n1q090k0v0m141k080o0b0i413x04343a1z1g2j" },
	["Ancient One"] = { "side", 42, 885223, { 4.48,3.26,6.15,0.00,-0.59,-0.29,0.00,0.11,-2.24 }, "3x4y3k3h1e1c3h110w3g0m0h2m0w2f1j0b1l270p2h1p0l1y2m0w2f1j0b1l270p2h1p0l1y1f0m2y0r0c1p1f0m2y0r0c1p840n9g6k2g7w5v3k6u4m1y619n0m12524f347l338s782b8i8c2j9x9m6h0v5u1q5h110506553l2n4m2410210j2k2z47532j3u4a0a26243e1v3y2p173z3g0v0i1i1b22090w1m0y1f1c09242e2d0n1q" },
}
local SS, RS = game:GetService("ServerStorage"), game:GetService("ReplicatedStorage")
local src = SS:FindFirstChild("FishBatch5aImport")
assert(src, "ServerStorage.FishBatch5aImport is missing")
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
		table.insert(out, ("%s: SKIPPED, %d parts here, %d expected%s (compare with FishBatch5a_manifest.json)"):format(name, #order, count, if #order == count then " but the names differ" else ""))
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
		np.Transparency = if piece:find("__g", 1, true) then 0.25 else (tonumber(piece:match("__t(%d+)$")) or 0) / 100 -- (__tNN = see-through plastic)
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
game:GetService("ChangeHistoryService"):SetWaypoint("Import fish batch 5a")
table.insert(out, 1, ("%d of %d fish put into FishModels (replaced ones are in ServerStorage.FishModelsOld)"):format(built, #names))
print(table.concat(out, "\n"))
return table.concat(out, "\n")
