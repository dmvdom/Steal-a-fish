-- Written by assets/blender/fish_batch5c.py (export). Puts the 16 intergalactic fish of the Lost Dimension into the game.
-- Run in Studio (Edit) after inserting the uploaded FishBatch5c_1.glb / _2.glb (or FishBatch5c.glb) under
-- ServerStorage.FishBatch5cImport (one model, or a folder with both).
-- Every fish found there replaces the template of the same name in ReplicatedStorage.FishModels; the old
-- template moves to ServerStorage.FishModelsOld (nothing is deleted). A fish with a missing or misshapen
-- part is reported and left alone, so the script can be run again; a partial upload is fine too.
local KEEP_OLD_VIEW = true -- false = use the View each model was designed for, when the old one differs
-- name = { View, number of parts, checksum of the part names, { box size xyz, average part centre xyz,
-- average eye centre xyz (both from the middle of the box) }, part sizes in 1/100 stud, two base-36 digits each }
local FISH = {
	["Gloop Fry"] = { "side", 19, 113428, { 2.01,2.06,2.69,0.01,-0.26,-0.50,0.01,-0.16,-1.23 }, "2l1y0v2w100x2525171k1k0e0x0z07150l10150l103n3c3r2c2b1h0p1h2c2m1a1j443445260h0b1414082i2j240z140x0v391u0g4g110d0d05" },
	["Jetpack Guppy"] = { "side", 31, 154155, { 1.68,1.39,2.56,0.00,-0.02,-0.42,0.00,0.01,-0.99 }, "1j140e1s0c0c2w18122w0v0n2r0k0b0u1k0u0u1k0u2u1s2n25172n0f080e230o1p2j172s392p3g4o1b2p2b100u2g11122f2p1a0l07092h1g260z0j0e250a0f2r0i0e1w1h0y1q110z1d140w190r0w0y0x110v0k0q072a1d03311l0x0d06" },
	["Tri-Eye Tetra"] = { "side", 32, 389276, { 1.24,2.55,2.30,-0.00,-0.04,-0.29,-0.00,0.27,-0.80 }, "2m2z190m0v0m13100j0i0v0q2j2k0o081p24041x2u0q1b0l0p1n0e0q1b0l0p1n0e081q22041x2s2i3f291p1i2a28390j232t0i0w08092k2j0s1t2l181k1k161r2b0h1e21131718121c1i0g0u14170p0o0w0727150436180j09051z1r0j280c0b" },
	["Helmet Goldfish"] = { "side", 30, 814284, { 1.64,2.80,1.98,0.00,-0.05,-0.29,0.00,0.35,-0.58 }, "082f090e0f0e24120y250s0l210h0a4b443523160z0j160m0909070909070909073c123b2k2h221n1b2o1i0w2h413v1z1u220u1a0m0e4k4c4l1f1o094g4g3n111b10131h1l160h1o111b10131h1l160h1o0k0i060c0c04230l0g" },
	["Martian Crab"] = { "front", 34, 330555, { 2.94,2.20,2.67,0.02,-0.04,-0.07,0.01,0.67,-0.98 }, "2o2l1d86212g8227217c0z0r3p2a143e1x0g2w1j0b3v4f483c0m2l1j0q10112e0k1n0q0l132e0g1h0q140z2e0n1j0q10112e0k1n0q0l132e0g1h0q140z2e0n1z0g0e2z1h40531f4z1n0u0u0p0c082c1b2b4h154f4h154f040n040a0b0b2o0q2l4x174u1c0a06" },
	["UFO Flounder"] = { "side", 29, 408462, { 2.66,2.11,2.91,-0.01,0.05,-0.28,-0.00,0.38,-0.52 }, "040v050d0e0d241910200z0m1q0p0i2i0a5o2r055v2i0a5o2r055v2j1y2o3u1t47241s2c2z1n3a29092g5b0q5w4f0c4y4f0c4y4i0c4r5m10670a051728091b5b0s5w1o0z0i150i0a1t0p0i130v1b081w0z042h0w0b0a05" },
	["Laser Swordfish"] = { "side", 35, 37762, { 2.16,2.28,4.50,-0.00,-0.31,0.38,0.00,-0.23,-0.28 }, "2o18152p0w0q2m0k0e053a35053c390721331s0l1f220h0z1s0l1f220h0z2i1o2u27142u2g1t0t2d1k0r200d0r2n0k0g211j1a1y121a21050t1l19181j0v18080s1b1l050t140x15130n1515050t0n0m190m0e110a3g140p050t044j1o1x0k391r0a0u0h153p0x0x16" },
	["Blorp"] = { "side", 28, 288653, { 1.78,2.41,1.94,-0.01,-0.28,-0.32,0.04,0.75,-0.74 }, "0w1j0l0j0l0k3h1w0x391k0b2u18044w4c484n1h3u4y2h2z1f1e1d1b1c1e190h0m1f1e1d1b1c1d190h0m1f1e1d1b1c1e190h0m1f1e1d1b1c1d190h0m3u2b0t3j2413480d0f1d0u1k3019060q0y1d0j1c0p2s1i0k" },
	["Tiny Planet Puffer"] = { "side", 29, 968155, { 2.40,2.17,2.33,-0.06,0.06,-0.22,0.08,-0.04,-1.07 }, "381b0w330y0f2s0l07071719141t0v141t0v0717194i4e4h3a1d0x4k4e424r38470x0o0l4o4h41080b0j1414120n0c0e642u2y5i3p340i0s0k0s1b0u5j5n3i5o3f40572v3h11090535090b2z0q0b110w1b071l0y03230v" },
	["Robo Shark"] = { "side", 37, 619551, { 2.48,1.76,3.88,-0.00,-0.21,-0.07,0.00,-0.04,-1.17 }, "2x0u152s0c0d2v1h1t0b1t1u0e0s122013220x0o1c2013220x0o1c2n1u4a0e0h0e2g0y4a281b342s292v2u150j050z072t0u0r1q0o2f2r2s1r2f0p1c2g2i1o25161n3i0m1n3s0w1s2j2k0722221l1t101m262a071m1g1j1f0t1i1n1s08110x1r0w0j1f0a3o1k11170a0d0w102k142c" },
	["Alien Queen Jelly"] = { "front", 41, 884064, { 2.48,4.99,2.14,0.06,-0.81,-0.13,0.04,0.47,-0.51 }, "1a0y0a1g0y0a1c150a0l100b0u110b0g130e1p150a16150a0x1c0a0k160b0j160b0k180e19150a1j150a0y1c0a0u100b0m110b0h130e1m0y0a100y0a0u150a4n3w1968500s4g443r543f3o321e112v0o0g2m0d0e3c5u3j6l2d215m2o4w572o4k1n0q0p2d1w2b5u0g54610i5c3k331h0p08070t1i0u6d552i3k1q11" },
	["Starship Whale"] = { "side", 45, 676476, { 3.17,2.47,3.95,0.00,-0.36,-0.22,0.00,-0.41,-1.37 }, "4j12134j0t0r4k0i0f2613262l0y292613262l0y294f2k49481q491u1u2e120w0s1i0e1o2v0r2z4m291i2r0g2g504f2g0b161w6s1a2a6b0r1u6x352r4g0p0y460l1r4k0l0k492f20421s1z4h261b4p071a470r0w3j221r3d1h1t3k1s183q06173b0n0w2l1l1o2h141p2m1e1a2r09172a080v4716241j0u1n1s1k151o0z1f1g181o5k0m231j090w" },
	["Galaxy Serpent"] = { "side", 45, 118252, { 2.64,3.21,5.14,-0.00,-0.20,-0.40,-0.00,0.90,-1.55 }, "645d1q4r4e184t3q164k4e142y1815300x0q2w0j0d2u1n3w2i1l3x7c6h4q0l0g0l1w0y2g0v1d362t0r0a1r252o190y13100j0l1q1o1x232q231g332p1z1y1816100g231z1c2530261h37391p180y19230u271i1s23262z1g2w36221g1d180k23261t1f1x2k2h1c3g2b1p1h1g1y1w1j1f1i2r0z26311c0x1z0v11250o1u2y0k0l1b041u1p1v1517" },
	["Antimatter Dragon"] = { "side", 45, 215744, { 3.19,2.80,5.05,0.01,-0.30,-0.21,0.15,0.32,-1.74 }, "141g1g141g1g3q130x0i0o0g314m1x2i3w312i5i3h2i3w31314m1x2i5i3h1s31441s31440g15452e57612e5761230q2o0c0x0e0c0x0e16232c15243q1220241u213s1u2k3u221y1u1x2h371x2q39231h1i1p34291p2q2g1q201y1b3g221b2c1x15261z152j2e151l1x17171o0v1z280v181s100z1j111e1e0r0f1d0q0u0t0w1x0x0n131e141s0v" },
	["Cosmic Overlord"] = { "front", 40, 843831, { 4.31,4.40,3.06,0.03,-0.74,-0.39,0.03,-0.02,-0.78 }, "1r3l2b1g1n2r0q170z2q3o1m311t1u151k0q223m1t2e1o1g0t1a0t1t3n2b1g1m2r0u180z2u3o1n301s1t171k0q233m1s2f1n1g0v1c0tbqbt6v2b0l2830300y2u100e2h2a080w1a0a5j574198342r4u1a35341h14b87a60be7a631f1i1f2k1i2jam6b6a5o212p3t2u3r3g2b1v2w2w290x0c0a4s3f474w1l0w" },
	["First Star"] = { "front", 34, 32862, { 4.09,5.05,2.89,0.07,-0.53,0.03,0.07,0.18,-0.43 }, "111q0n181m0l0u1e0e10240n15210l0l1s0f0z2e0n0w2b0l0p210f0y240n15210l0m1r0f171p0n131n0m0l1e0f8t980b7i6y0cambb082r1b0n2i0y0a240l0961622e1w090a6f6f0can937k622u13352r1oa1323p3v2t2b9fa00s100n0c2m0a060h0a052c0q07" },
}
local SS, RS = game:GetService("ServerStorage"), game:GetService("ReplicatedStorage")
local src = SS:FindFirstChild("FishBatch5cImport")
assert(src, "ServerStorage.FishBatch5cImport is missing")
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
		table.insert(out, ("%s: SKIPPED, %d parts here, %d expected%s (compare with FishBatch5c_manifest.json)"):format(name, #order, count, if #order == count then " but the names differ" else ""))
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
game:GetService("ChangeHistoryService"):SetWaypoint("Import fish batch 5c")
table.insert(out, 1, ("%d of %d fish put into FishModels (replaced ones are in ServerStorage.FishModelsOld)"):format(built, #names))
print(table.concat(out, "\n"))
return table.concat(out, "\n")
