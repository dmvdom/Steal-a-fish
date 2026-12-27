-- Shows pixel fish in Studio (Edit) before they are uploaded. For looking and testing only: nothing here is saved.
-- Reads the text files of `voxfish.py pack` from ServerStorage.ImportData ("<Fish>~1", "<Fish>~2" ...) and puts
-- templates like the real ones into `TARGET` (default: a new folder workspace.VoxTest, in a row), and the pictures of the
-- skins into ReplicatedStorage.FishSkins when that folder is missing. Run it with loadstring("local ONLY, TARGET = {...}, folder\n" .. Source).
local AssetService = game:GetService("AssetService")
local data = game:GetService("ServerStorage"):FindFirstChild("ImportData")
assert(data, "no ServerStorage.ImportData")

local DIRS = { Vector3.xAxis, -Vector3.xAxis, Vector3.yAxis, -Vector3.yAxis, Vector3.zAxis, -Vector3.zAxis }

-- the picture all fish share: 16 x 16 x 16 colours, one pixel block each (see voxfish.atlas)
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

local function piece(p, q: string, at: number, picture)
	local em = AssetService:CreateEditableMesh()
	local normals, uvs, verts = {}, {}, {}
	for i, d in DIRS do
		normals[i] = em:AddNormal(Vector3.new(d.X, d.Z, -d.Y)) -- z up, nose +y -> y up, nose -z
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
	part.Name = p.n
	part.CFrame = CFrame.new(mid)
	part.Anchored = true
	if not p.n:find("__n") then
		part.TextureContent = picture
	end
	part.Material = if p.n:find("__n") then Enum.Material.Neon else Enum.Material.SmoothPlastic
	local hex = p.n:match("__c(%x%x%x%x%x%x)")
	if hex then
		part.Color = Color3.fromHex(hex)
	end
	local clear = p.n:match("__t(%d+)")
	if clear then
		part.Transparency = tonumber(clear) / 100
	end
	return part
end

local FishSkins = require(game:GetService("ReplicatedStorage").Shared.FishSkins)
local function skins(picture)
	local RS = game:GetService("ReplicatedStorage")
	if RS:FindFirstChild("FishSkins") then
		return
	end
	local f = Instance.new("Folder")
	f.Name = "FishSkins"
	f.Archivable = false
	for _, name in { "Normal", "Golden", "Diamond", "Cosmic" } do
		local holder = Instance.new("MeshPart")
		holder.Name = name
		holder.TextureContent = if name == "Normal" then picture else atlas(function(c)
			return FishSkins.tint(c, name)
		end)
		holder.Parent = f
	end
	local sa = Instance.new("SurfaceAppearance")
	sa.Name = "Rainbow"
	sa.ColorMapContent = atlas(function(c)
		local v = 0.58 + 0.42 * (0.3 * c.R + 0.59 * c.G + 0.11 * c.B) ^ 0.7
		return Color3.new(v, v, v)
	end)
	sa.Parent = f
	f.Parent = RS
end

local folder = TARGET
if not folder then
	local old = workspace:FindFirstChild("VoxTest")
	if old then
		old:Destroy()
	end
	folder = Instance.new("Folder")
	folder.Name = "VoxTest"
	folder.Archivable = false
	folder.Parent = workspace
end

local picture = atlas()
skins(picture)
local names = {}
for _, v in data:GetChildren() do
	local n = v.Name:match("^(.-)~1$")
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
	local head = game:GetService("HttpService"):JSONDecode(text:sub(1, cut - 1))
	local model = Instance.new("Model")
	model.Name = name
	model:SetAttribute("View", head.view)
	model:SetAttribute("BaseSize", 7)
	model:SetAttribute("Pixel", true)
	local at = cut + 1
	for _, p in head.parts do
		local ok, err = pcall(function()
			piece(p, text, at, picture).Parent = model
		end)
		if not ok then
			table.insert(report, `{name} {p.n}: {err}`)
		end
		at += p.len
	end
	if not TARGET then
		local _, s = model:GetBoundingBox()
		model:ScaleTo(10 / math.max(s.X, s.Y, s.Z))
		model:PivotTo(CFrame.new(#folder:GetChildren() * 11, 400, 0) * CFrame.Angles(0, math.rad(60), 0))
	else
		local had = TARGET:FindFirstChild(name)
		if had then
			model:SetAttribute("BaseSize", had:GetAttribute("BaseSize"))
			had:Destroy()
		end
	end
	model.Parent = folder
	table.insert(report, `{name} {#model:GetChildren()} parts`)
	task.wait()
end
return table.concat(report, "\n")
