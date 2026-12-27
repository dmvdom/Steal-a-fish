-- Written by assets/blender/fish_batch7a.py (export). Puts five rebuilt Mythic and Secret fish into the game.
-- Run in Studio (Edit) after inserting the uploaded FishBatch7a.glb as ServerStorage.FishBatch7aImport.
-- Every fish found there replaces the template of the same name in ReplicatedStorage.FishModels; the old
-- template moves to ServerStorage.FishModelsOld (nothing is deleted). A fish with a missing or misshapen
-- part is reported and left alone, so the script can be run again; a partial upload is fine too.
local KEEP_OLD_VIEW = true -- false = use the View each model was designed for, when the old one differs
-- name = { View, number of parts, checksum of the part names, { box size xyz, average part centre xyz,
-- average eye centre xyz (both from the middle of the box) }, part sizes in 1/100 stud, two base-36 digits each }
local FISH = {
	["Megalodon"] = { "side", 40, 919102, { 2.74,2.63,4.65,0.00,-0.32,-0.37,0.00,-0.10,-1.57 }, "3f0x0v3g0p0n3g0s0p3g0g0b2l1s2q2l1s2q3q2p453h264o3s2w3m412p4f340k0y3j1k2g3o1n2m2c0y0u3e0n063o543k1t2q3w3f1q283l4z2x3j1e0y3f2m1g342c1y2x1g20331x1o310r0b2z32202o0g0z252u1q20121p220t1i1o1g1l1b131l180o1l19071b0k0t1a0l5q390o0p1q0m0i1g03221f3m1l2b" },
	["Phantom Megalodon"] = { "side", 30, 545342, { 2.86,2.42,4.72,-0.00,-0.32,-0.49,0.00,-0.13,-1.66 }, "3f152k3j0k0b3d1a0q2n17372p193k2n17372p193k3l454k0f15162f130z3h3o383d1y2x21100u3i3j1p332v1p0m2c301m2123171k1l0i32472z331o2g1v1p08152b22271u0a0r1d071j1x161j1r080r190m4n3r0e5z423f202s" },
	["Bone Shark"] = { "side", 35, 17655, { 2.75,2.84,4.74,-0.03,-0.46,-0.75,-0.00,-0.23,-1.58 }, "3m223j330s0q330m0k330o0m340d0a2517332e1e3a2q1m3k2517332e1e3a2q1m3k3h3p4h2p24392m163e090k0n351l2k3b1o2p1w100u320j063j3t1s0p170p171a171n2x1n0d4l3o0l2r1z03373l032v442y3h1s2f2j1k1i1g1r0e684b035u2x035p3e3b1o2g0a0u08" },
	["Abyssal Dragonfish"] = { "side", 43, 141629, { 1.73,2.53,6.03,0.00,0.03,-0.32,0.00,0.30,-1.58 }, "2o0z0y2p0t0r2o0w0s2p0h0d1b0y1f1t1b1u1b0y1f1t1b1u2e3a3l2k131y1x0t1z3f2z27423j542z2y40315c591419132t6n5h261u212d1x261b0t0u2m0p06242u2g051m2e263c3w1m292b051g1z1p332s1f1u290519191j351l181z23051h171b2w1o111n1w051a1s1429210r0y1m050r1r0t1o1v0h101f0524190h382s2f1y2j" },
	["Thunder Ray"] = { "top", 44, 485536, { 4.60,1.85,5.38,-0.01,-0.54,-1.08,0.00,-0.49,-2.20 }, "2y0y0y2z0q0r2z0t0t2x0f0a2w1g202l1a5j2k0l5j2j1k2z46391x290v0g3r1q282u0m0a0k0l1o0o0n0o0n0n1r0o0m0t0j0n1p0j0k0t0k0e1i2a0e3p1s0r411h0d092214262g0v1o1z11221q0d372x13201h0s1k2l0y1s1p0e3b190o1n2u0v2a1x0c1j2214262g0v1o1z11221q0d372x13201h0s1k2l0y1s1p0e3b190o1n2u0v2a1x0c1j" },
}
local SS, RS = game:GetService("ServerStorage"), game:GetService("ReplicatedStorage")
local src = SS:FindFirstChild("FishBatch7aImport")
assert(src, "ServerStorage.FishBatch7aImport is missing")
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
		table.insert(out, ("%s: SKIPPED, %d parts here, %d expected%s (compare with FishBatch7a_manifest.json)"):format(name, #order, count, if #order == count then " but the names differ" else ""))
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
game:GetService("ChangeHistoryService"):SetWaypoint("Import fish batch 7a")
table.insert(out, 1, ("%d of %d fish replaced (the old ones are in ServerStorage.FishModelsOld)"):format(built, #names))
print(table.concat(out, "\n"))
return table.concat(out, "\n")
