-- Shows the mini-game models in Studio before they are uploaded. For looking and testing only: nothing here is saved.
-- Reads the text files of `mini/voxmini.py pack <folder>` ("Slam Shark~1", "Slam Shark~2" ...: StringValues) and builds
-- ReplicatedStorage.MiniModels["<name>"] from them, exactly like the import script does (VoxMini_import). Works in Edit
-- and on the client in a playtest.
-- Run it with loadstring("local ONLY, DATA = nil, nil\n" .. Source)():
--   ONLY   { "Slam Shark", ... } or nil = all
--   DATA   the folder with the texts; nil = ReplicatedStorage.MiniImportData, then ServerStorage.MiniImportData
local AssetService = game:GetService("AssetService")
local HttpService = game:GetService("HttpService")
local RS = game:GetService("ReplicatedStorage")
local data = DATA or RS:FindFirstChild("MiniImportData") or game:GetService("ServerStorage"):FindFirstChild("MiniImportData")
assert(data, "no MiniImportData in ReplicatedStorage or ServerStorage")

local DIRS = { Vector3.xAxis, -Vector3.xAxis, Vector3.yAxis, -Vector3.yAxis, Vector3.zAxis, -Vector3.zAxis }

-- the picture all pixel models share: 16 x 16 x 16 colours, one pixel block each (see voxfish.atlas)
local CELL = 4
local function atlas()
	local n = 64 * CELL
	local img = AssetService:CreateEditableImage({ Size = Vector2.new(n, n) })
	local buf = buffer.create(n * n * 4)
	for r = 0, 15 do
		for g = 0, 15 do
			for b = 0, 15 do
				local c = Color3.fromRGB(r * 17, g * 17, b * 17)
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

-- the picture that is in the game already, or one made here
local skins = RS:FindFirstChild("FishSkins")
local picture = if skins and skins:FindFirstChild("Normal") then (skins.Normal :: MeshPart).TextureContent else atlas()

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

local folder = RS:FindFirstChild("MiniModels")
if not folder then
	folder = Instance.new("Folder")
	folder.Name = "MiniModels"
	folder.Archivable = false
	folder.Parent = RS
end

local names = {}
for _, v in data:GetChildren() do
	local n = v.Name:match("^(.+)~1$")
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
	local model = Instance.new("Model")
	model.Name = name
	local at, meshes = cut + 1, {}
	local ok, err = pcall(function()
		for _, m in head.meshes do
			meshes[m.n] = piece(m, text, at)
			at += m.len
		end
		-- the same as in mini/import_mini_template.luau
		for _, w in head.parts do
			local part = meshes[w.mesh]:Clone()
			part.Name = w.name
			part.Anchored = true
			part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = false, false, false, false
			part.Massless = true
			local turn = CFrame.Angles(0, math.rad(w.yaw), 0)
			part.CFrame = CFrame.new(w.at[1], w.at[2], w.at[3]) * turn
			if w.joint then
				part.PivotOffset = part.CFrame:ToObjectSpace(CFrame.new(w.joint[1], w.joint[2], w.joint[3]) * turn)
			end
			local glow = w.mesh:find("__n", 1, true) ~= nil
			part.Material = if glow then Enum.Material.Neon else Enum.Material.SmoothPlastic
			part.Color = Color3.fromHex(w.mesh:match("__c(%x%x%x%x%x%x)") or "ffffff")
			local clear = w.mesh:match("__t(%d+)")
			part.Transparency = if clear then tonumber(clear) / 100 else 0
			part.TextureContent = if glow then Content.none else picture
			part.Parent = model
		end
	end)
	for _, m in meshes do
		m:Destroy()
	end
	model.WorldPivot = CFrame.identity
	if ok then
		local had = folder:FindFirstChild(name)
		if had then
			had:Destroy()
		end
		model.Parent = folder
		table.insert(report, `{name}: {#model:GetChildren()} parts`)
	else
		model:Destroy()
		table.insert(report, `{name}: FAILED {err}`)
	end
	task.wait()
end
return table.concat(report, "\n")
