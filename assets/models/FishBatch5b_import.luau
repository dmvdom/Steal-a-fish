-- Written by assets/blender/fish_batch5b.py (export). Puts 15 fish of the Lost Dimension into the game.
-- Run in Studio (Edit) after inserting the uploaded FishBatch5b_1.glb / _2.glb (or FishBatch5b.glb) under
-- ServerStorage.FishBatch5bImport (one model, or a folder with both).
-- Every fish found there replaces the template of the same name in ReplicatedStorage.FishModels; the old
-- template moves to ServerStorage.FishModelsOld (nothing is deleted). A fish with a missing or misshapen
-- part is reported and left alone, so the script can be run again; a partial upload is fine too.
local KEEP_OLD_VIEW = true -- false = use the View each model was designed for, when the old one differs
-- name = { View, number of parts, checksum of the part names, { box size xyz, average part centre xyz,
-- average eye centre xyz (both from the middle of the box) }, part sizes in 1/100 stud, two base-36 digits each }
local FISH = {
	["Mosaic Goby"] = { "side", 45, 537589, { 1.95,1.76,2.82,0.00,-0.10,-0.23,0.00,0.09,-1.15 }, "2n15112n0s0o2j0h091g1f1d0n0s0p1b1l1i0y17141g1f1d0n0s0p1b1l1i0y17142o18132l1t1e2a0v1e04232b2l2e212h1i1x2d0v1z2d3b2l2q2u3j2q1z1z1n0a0f2n0a0f2l0m0i1s1e121l0u110l0a0h1n0c0h170c0h1t180i1c140z170o0y120j0z0s0g0z1h090h1c0r0z1h120z0w0x1a0s0i0w0442280n1v1f0v2d1x07461f0y3i2d0y2d1w" },
	["Wisp Fry"] = { "side", 20, 823413, { 1.91,2.13,2.69,-0.00,-0.24,-0.26,0.00,-0.45,-1.00 }, "22251f0j1n0x3u1c143v160s3o0m0c1k0u1p1k0u1p3u2u2z0d0a062w0a0h3u0x0n2f2b29293s2t2r2v312g2n1f1y3d2w2r302p1r2h25172f1d1h211f" },
	["Spark Sardine"] = { "side", 25, 626192, { 1.54,1.71,3.27,-0.00,-0.11,-0.49,0.00,-0.03,-1.27 }, "2a14132b0t0p2b0i0e1h0q1u1h0q1u231k3a1o11391u131p0c422c0f212b120b0f1m080d2a0g0e1f17161d0x161h0q17060j0l08100r120x14110p14110e0q0n0q180m0g0z0x3z3b0o403m" },
	["Vase Hermit"] = { "front", 28, 209170, { 2.54,1.98,3.26,-0.00,-0.21,-0.29,0.00,0.33,-0.71 }, "631o2i5u21232p1b0z2m0x0g2b0l063u4t5t2p0u262s2r2d3q3r3v3u212p5a47562h0r181j101417280r1o100h1c280g1i101616280t1j101417280r1o100h1c280g1i101616280t0u0k06210a092i0q0b0g0603" },
	["Lantern Ghostfish"] = { "side", 24, 630780, { 2.24,2.50,3.89,0.00,-0.33,-0.47,0.00,-0.27,-0.83 }, "3z2e1m3x19113x0y0m3p0l0a1p2a1e1p2a1e401f133l2g353a1l350p0k0n08212k0u1n0u1e1l1e1t451t0k3d3k0n0b080z0e0d3t0n0f2n1u1g2f181d1m1a1l1h0r18044h3f08472y" },
	["Battery Blowfish"] = { "side", 24, 910512, { 2.15,2.33,3.21,-0.00,-0.09,-0.55,0.00,0.02,-1.51 }, "240v0g3g1c0y3c0w0g330m081c191e1c191e3z3w1k3m3k0y44403s490z184a462h450y0b2q1i0k1d0n063g0d0f300f074l59334t5h2v0c0q1t0y0w0s0c1l140o0e0r1a0x16120i07" },
	["Centurion Crab"] = { "front", 40, 192142, { 3.00,2.46,3.00,0.17,-0.45,-0.17,0.19,-0.37,-0.56 }, "4o2c1t731p2q7g1v1p8729181q1v0q0o220b0c0r0c1y240z0n3u5l0b4k6q3u2s4b3s2e392m170o2h0v0a240k044c1u3i470y311j0y12112j0m0q150n1m0y0o122j0j0r150m1g0y170z2j0p0q150o1j0y12112j0m0r150n1m0y0o122j0j0r150m1g0y170z2j0p0r150o190e062b0m06491w0f4x220f3e0b0k" },
	["Phantom Betta"] = { "side", 32, 874896, { 1.41,3.00,3.26,-0.00,-0.11,-0.72,0.00,0.08,-1.38 }, "0u1o1v04210m0u1t1n2e0w0v2e0r0n2d0f0b111n14111n140z1y100z1y100h2c1i0h2c1i0f1p1m0f1p1m1w1w2n290z0x1f112m270906271u1z241p1w0p09092c0h091q1r1m0f5l1x1a121i048c42096z3d15191v0f4f2f0u0r1h04784009603g" },
	["Thundercloud Jelly"] = { "front", 43, 365526, { 2.40,3.22,1.92,0.03,-0.19,-0.25,-0.00,0.42,-0.82 }, "1h1s0f1d1n0c161f0a1h1z0f1e1u0c161q0a1e230f1a1x0c121s0a1c1r0f191m0c111h0a0a130a0c140c0e150f0a180a0c190c0e1a0f0a0y0a0c0z0c0e100f0a100a0c110c0e120f0a120a0c130c0e140f3e0z1n1x1b122w190p2q0x0a2c0l04301b0y6o2w4r3a1c2n4q2p36551l3x170d0a3a0c0a0y04032i0m050l0e04070c09" },
	["Treasure Chest Turtle"] = { "side", 39, 379910, { 3.26,2.92,3.68,-0.01,-0.51,-0.11,0.00,-0.37,-1.70 }, "29120u290r0i230h081x0q1q1a0a181n0l1s1f0h1j1x0q1q1a0a181n0l1s1f0h1j110i230o091a110i230o091a29130x261c2g481y8i4y1w6c100z263h0u2f191n3d3i1i201g0a0b1g1w241k2a16260m3p5q394s57695n4o1s2a4g442n4g3l2p4g471u5l1x31442l444c0j4c4g1o4g0w0r1f080803" },
	["Stormwing Ray"] = { "top", 45, 918521, { 3.92,1.31,3.60,-0.00,-0.37,-0.38,0.00,-0.29,-1.14 }, "2s260t2t0z0z2u0o0o2s0e0b2q121228144s280i4s1z1d1p2h1b1f2l0o1r1408062r0f0f0k0h10100k1g0y0m1o0m0f1y0s080518134g180g4g1h0h251d0i1k180u4m180h4m140e281d0i1r180o461e091g1d0i1j180g28110a0i190f0c18134g180g4g1h0h251d0i1k180u4m180h4m140e281d0i1r180o461e091g1d0i1j180g28110a0i190f0c" },
	["Ghost Galleon Whale"] = { "side", 32, 962704, { 3.35,4.37,4.39,-0.01,-0.51,-0.51,0.00,-0.70,-1.54 }, "4p13124p0w0t4q0i0f2f162e2f162e2n132d2n132d4n16164l2k614c1t5z4x5d35041c1d4p202c3h0y3u241e2t2s224s2s384s3o4v6q2w5t6b2k3g3h3j2c2p2t363s4e0n1z4q0h0f3x261z3p1p213h1j0d2s1n1x2n172258183c1c181v6k0d1x" },
	["Thunder Drake"] = { "side", 44, 549732, { 3.11,3.08,5.25,-0.02,-0.27,-0.53,0.00,0.33,-1.72 }, "4p1b1z4t0g0k0x364o483n2u473m2m3k1f1d3l110x3k0n0g2t4k3x2t4k3x3s5r543s5r541x504r1x504r3c21472s1i46130506511h1p230s2q3h0w0d1y282g1s1e172921252d2v25252c1e2h1k2o292m1y221y2c2m232f201n2c1u102h2c2k1q1q1z251k1i1t1x241r1a1924160t1l1c1k180u1e1p0s0x1h0v2i3a0h392x2g151w5z1922" },
	["Atlantean Sea Dragon"] = { "side", 44, 86700, { 3.01,3.73,5.28,0.00,-0.53,-0.47,0.00,0.34,-1.82 }, "614j1l3j1g1e3k120x3j0n0h2h3k212m3n272h3k212m3n272t1w433c4p437e5w4r8d6q2g200i2m3i0w0h1r1y2e1k1a151r2o211i1s2z242d231w2c192x0u0o222p2t1r2k34282a221z27262b3g2t1w3a30241k2a1v142q2134241r341z1u231z1n1m1w1s2h2o1i2w201e1c2a180t1n1d272517291h0y1o1r0u151g0u0e0c0z444c0s0v1c" },
	["Egg-Keeper Dragon"] = { "front", 31, 451637, { 5.98,5.21,3.86,-0.29,-0.45,-0.18,0.07,0.03,-0.61 }, "76614a855e677762451z1h20404e1k403y13403i0pax9nam9v8j9795bm9k3k3r3e3w2n41404841an74alaw78ae6tbz3e0c08042d0y2f1h0906403r0m1h131z201o0v0v1u0x2s23152p121w6h7k327o7p3y5e8k396h7k327o7p3y5e8k39" },
}
local SS, RS = game:GetService("ServerStorage"), game:GetService("ReplicatedStorage")
local src = SS:FindFirstChild("FishBatch5bImport")
assert(src, "ServerStorage.FishBatch5bImport is missing")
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
		table.insert(out, ("%s: SKIPPED, %d parts here, %d expected%s (compare with FishBatch5b_manifest.json)"):format(name, #order, count, if #order == count then " but the names differ" else ""))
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
game:GetService("ChangeHistoryService"):SetWaypoint("Import fish batch 5b")
table.insert(out, 1, ("%d of %d fish put into FishModels (replaced ones are in ServerStorage.FishModelsOld)"):format(built, #names))
print(table.concat(out, "\n"))
return table.concat(out, "\n")
