-- Shows the pixel eggs in Studio before they are uploaded. For looking and testing only: nothing here is saved.
-- Reads the text files of `voxegg.py pack` ("1_Common~1", "1_Common~2" ...: StringValues) and builds the real templates
-- in ReplicatedStorage.EggModels, exactly like the import script does (VoxEgg_import). Works in Edit, and on the client
-- in a playtest: then the menus and the hatch show use the new eggs at once, and with SWAP = true the eggs that the
-- server has already put into the world get the new look on this screen too (nests, hatcheries, hands).
-- Run it with loadstring("local ONLY, SWAP, DATA = nil, true, nil\n" .. Source)():
--   ONLY   { "1_Common", ... } or nil = all
--   SWAP   true = also change the eggs that are in the world now
--   DATA   the folder with the texts; nil = ReplicatedStorage.EggImportData (a playtest has no ServerStorage), then
--          ServerStorage.ImportData
local AssetService = game:GetService("AssetService")
local HttpService = game:GetService("HttpService")
local RS = game:GetService("ReplicatedStorage")
local data = DATA or RS:FindFirstChild("EggImportData") or game:GetService("ServerStorage"):FindFirstChild("ImportData")
assert(data, "no ReplicatedStorage.EggImportData and no ServerStorage.ImportData")

local DIRS = { Vector3.xAxis, -Vector3.xAxis, Vector3.yAxis, -Vector3.yAxis, Vector3.zAxis, -Vector3.zAxis }
local FishSkins = require(RS.Shared.FishSkins)

-- the picture all pixel models share: 16 x 16 x 16 colours, one pixel block each (see voxfish.atlas)
local CELL = 4
local function atlas(change: ((Color3) -> Color3)?)
	local n = 64 * CELL
	local img = AssetService:CreateEditableImage({ Size = Vector2.new(n, n) })
	local buf = buffer.create(n * n * 4)
	for r = 0, 15 do
		for g = 0, 15 do
			for b = 0, 15 do
				local c = Color3.fromRGB(r * 17, g * 17, b * 17)
				if change then
					c = change(c)
				end
				local x0, y0 = ((r % 4) * 16 + g) * CELL, ((r // 4) * 16 + b) * CELL
				local px = bit32.bor(math.round(c.R * 255), bit32.lshift(math.round(c.G * 255), 8), bit32.lshift(math.round(c.B * 255), 16), 0xFF000000)
				for y = y0, y0 + CELL - 1 do
					for x = x0, x0 + CELL - 1 do
						buffer.writeu32(buf, (y * n + x) * 4, px)
					end
				end
			end
		end
	end
	img:WritePixelsBuffer(Vector2.zero, Vector2.new(n, n), buf)
	return Content.fromObject(img)
end

-- the picture that is in the game already, or one made here (with the golden and diamond ones, when they are missing)
local skins = RS:FindFirstChild("FishSkins")
local picture = if skins and skins:FindFirstChild("Normal") then (skins.Normal :: MeshPart).TextureContent else atlas()
if not skins then
	local f = Instance.new("Folder")
	f.Name = "FishSkins"
	f.Archivable = false
	for _, name in { "Normal", "Golden", "Diamond" } do
		local holder = Instance.new("MeshPart")
		holder.Name = name
		holder.TextureContent = if name == "Normal" then picture else atlas(function(c)
			return FishSkins.tint(c, name)
		end)
		holder.Parent = f
	end
	f.Parent = RS
end

local function piece(p, q: string, at: number): MeshPart
	local em = AssetService:CreateEditableMesh()
	local normals, uvs, verts = {}, {}, {}
	for i, d in DIRS do
		normals[i] = em:AddNormal(Vector3.new(d.X, d.Z, -d.Y)) -- z up, front +y -> y up, front -z
	end
	local h, lo = p.h, p.lo
	-- a mesh keeps the place of its points, so they go round its own middle
	local top = { 0, 0, 0 }
	for i = at, at + p.len - 1, 16 do
		for k = 0, 11 do
			top[k % 3 + 1] = math.max(top[k % 3 + 1], q:byte(i + k) - 35)
		end
	end
	local mid = Vector3.new(lo[1] + top[1] * h / 2, lo[3] + top[3] * h / 2, -(lo[2] + top[2] * h / 2))
	local function vert(x, y, z)
		local k = x * 65536 + y * 256 + z
		local v = verts[k]
		if not v then
			v = em:AddVertex(Vector3.new(lo[1] + x * h, lo[3] + z * h, -(lo[2] + y * h)) - mid)
			verts[k] = v
		end
		return v
	end
	for i = at, at + p.len - 1, 16 do
		local a = { q:byte(i, i + 15) }
		local v = {}
		for k = 0, 3 do
			v[k + 1] = vert(a[k * 3 + 1] - 35, a[k * 3 + 2] - 35, a[k * 3 + 3] - 35)
		end
		local r, g, b = a[13] - 35, a[14] - 35, a[15] - 35
		local key = r * 256 + g * 16 + b
		local uv = uvs[key]
		if not uv then
			uv = em:AddUV(Vector2.new(((r % 4) * 16 + g + 0.5) / 64, ((r // 4) * 16 + b + 0.5) / 64))
			uvs[key] = uv
		end
		local n = normals[a[16] - 34]
		for _, t in { { v[1], v[2], v[3] }, { v[1], v[3], v[4] } } do
			local f = em:AddTriangle(t[1], t[2], t[3])
			em:SetFaceNormals(f, { n, n, n })
			em:SetFaceUVs(f, { uv, uv, uv })
		end
	end
	local part = AssetService:CreateMeshPartAsync(Content.fromObject(em), { CollisionFidelity = Enum.CollisionFidelity.Box })
	part.CFrame = CFrame.new(mid)
	return part
end

-- the same as in import_eggs_template.luau
local function finish(part: MeshPart, w)
	part.Name = w.name
	part.Anchored = true
	part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = false, false, false, false
	part.Massless = true
	local glow = w.n:find("__n", 1, true) ~= nil
	part.Material = if glow then Enum.Material.Neon else Enum.Material.SmoothPlastic
	part.Color = Color3.fromHex(w.n:match("__c(%x%x%x%x%x%x)") or "ffffff")
	local clear = w.n:match("__t(%d+)")
	part.Transparency = if clear then tonumber(clear) / 100 else 0
	part.TextureContent = if glow then Content.none else picture
	part:SetAttribute("Pixel", true)
	if w.piece then
		part:SetAttribute("Piece", w.piece)
	end
	if w.skin then
		part:SetAttribute("Skin", true)
	end
	if w.spin then
		part:SetAttribute("Spin", Vector3.new(w.spin[1], w.spin[2], w.spin[3]))
		part:SetAttribute("Hub", Vector3.new(w.hub[1], w.hub[2], w.hub[3]))
		part:SetAttribute("Bob", w.bob)
	end
end

local folder = RS:FindFirstChild("EggModels")
if not folder then
	folder = Instance.new("Folder")
	folder.Name = "EggModels"
	folder.Archivable = false
	folder.Parent = RS
end

local names = {}
for _, v in data:GetChildren() do
	local n = v.Name:match("^(%d_%a+)~1$")
	if n and (not ONLY or table.find(ONLY, n)) then
		table.insert(names, n)
	end
end
table.sort(names)
local report = {}
for _, name in names do
	local text, i = "", 1
	while data:FindFirstChild(`{name}~{i}`) do
		text ..= data[`{name}~{i}`].Value
		i += 1
	end
	local cut = text:find("\n", 1, true)
	local head = HttpService:JSONDecode(text:sub(1, cut - 1))
	local model, whole, broken = Instance.new("Model"), Instance.new("Model"), Instance.new("Model")
	model.Name, whole.Name, broken.Name = name, "Whole", "Broken"
	whole.Parent, broken.Parent = model, model
	model:SetAttribute("Fx", head.fx)
	if head.fxColor ~= "" then
		model:SetAttribute("FxColor", Color3.fromHex(head.fxColor))
	end
	if head.light ~= "" then
		model:SetAttribute("Light", Color3.fromHex(head.light))
	end
	model:SetAttribute("Leaks", head.leaks)
	broken:SetAttribute("Cracks", head.cracks)
	local at, wrong = cut + 1, 0
	for _, p in head.parts do
		local ok, err = pcall(function()
			local part = piece(p, text, at)
			finish(part, p)
			part.Parent = if p.piece then broken else whole
		end)
		if not ok then
			wrong += 1
			table.insert(report, `{name} {p.n}: {err}`)
		end
		at += p.len
	end
	local had = folder:FindFirstChild(name)
	if had then
		had:Destroy()
	end
	model:SetAttribute("Parts", #whole:GetChildren() + #broken:GetChildren())
	if wrong == 0 then
		model.Parent = folder
		table.insert(report, `{name}: {#whole:GetChildren()} + {#broken:GetChildren()} parts`)
	end
	task.wait()
end

if SWAP then
	-- the eggs in the world keep their model and Root (labels, prompts and joints stay), only their parts change
	local ClamBuilder = require(RS.Shared.ClamBuilder)
	local count = 0
	for _, egg in workspace:GetDescendants() do
		local rarity = egg:IsA("Model") and egg:GetAttribute("Rarity")
		local root = rarity and egg.PrimaryPart
		if not root or egg:GetAttribute("Pixel") or (egg.Name:sub(-3) ~= "Egg" and egg.Name ~= "CarriedClam") then
			continue
		end
		local fresh = ClamBuilder.build(rarity, egg:GetAttribute("Variant"), 1, false, egg:GetAttribute("World"))
		if not fresh:GetAttribute("Pixel") then
			fresh:Destroy()
			continue
		end
		-- the size it was built in: 0.75 in your hands, 1 in a nest, more in a hatchery or on the fountain
		local light = root:FindFirstChildOfClass("PointLight")
		fresh:ScaleTo(if light then light.Range / 10 else 1)
		local ring = egg:FindFirstChild("Ring")
		for _, p in egg:GetChildren() do
			if p:IsA("BasePart") and p ~= root and p ~= ring then
				p:Destroy()
			end
		end
		fresh:PivotTo(root.CFrame)
		for _, p in fresh:GetChildren() do
			if p:IsA("BasePart") and p ~= fresh.PrimaryPart then
				for _, w in p:GetChildren() do
					if w:IsA("WeldConstraint") or w:IsA("Weld") then
						w.Part0 = root
					end
				end
				p.Parent = egg
			end
		end
		egg:SetAttribute("Pixel", true)
		fresh:Destroy()
		count += 1
	end
	table.insert(report, `{count} eggs in the world changed`)
end
return table.concat(report, "\n")
