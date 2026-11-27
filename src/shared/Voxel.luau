-- Voxel helpers: turn 2D pixel-art sprites and 3D voxel functions into merged parts.
-- All parts are welded to `root` (unanchored, massless, no collision).
local Voxel = {}

type Style = { material: Enum.Material?, transparency: number?, name: string?, rot: CFrame? }

local function makePart(model: Model, root: BasePart, size: Vector3, pos: Vector3, color: Color3, style: Style?): Part
	local p = Instance.new("Part")
	p.Name = (style and style.name) or "Body"
	p.Size = size
	p.CFrame = root.CFrame * CFrame.new(pos) * ((style and style.rot) or CFrame.identity)
	p.Color = color
	p.Material = (style and style.material) or Enum.Material.SmoothPlastic
	p.Transparency = (style and style.transparency) or 0
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Massless = true
	p.Anchored = false
	p.Parent = model
	local w = Instance.new("WeldConstraint")
	w.Part0 = root
	w.Part1 = p
	w.Parent = p
	return p
end
Voxel.makePart = makePart

local function isUpper(ch: string): boolean
	return ch:match("%u") ~= nil
end

local function isLetter(ch: string?): boolean
	return ch ~= nil and ch:match("%a") ~= nil
end

--[[
	Sprite format:
	  rows      = { "..AAB..", ... }  -- '.' is empty
	  view      = "side" (default, head on the left = -Z) | "front" (faces -Z) | "top" (row 1 = front)
	  depth     = max thickness in voxels for body pixels (odd numbers look best)
	  depthFor  = { [letter] = depth }  -- fixed thickness for some letters (e.g. a hammerhead's hammer)
	Uppercase letters are body pixels: their thickness grows with distance from the outline,
	so bodies come out rounded. Lowercase letters are thin (1 voxel) fins.
]]
function Voxel.sprite(model: Model, root: BasePart, sprite, colorOf: (string) -> Color3, styleOf: (string) -> Style?, vox: number)
	local rows = sprite.rows
	local H = #rows
	local W = 0
	for _, r in rows do
		W = math.max(W, #r)
	end
	local function at(x: number, y: number): string?
		local r = rows[y]
		if not r or x < 1 or x > #r then
			return nil
		end
		local ch = r:sub(x, x)
		if isLetter(ch) then
			return ch
		end
		return nil
	end

	-- distance (in pixels) from the outline for body pixels
	local dist: { [number]: number } = {}
	local queue: { number } = {}
	local function key(x: number, y: number): number
		return y * 1000 + x
	end
	for y = 1, H do
		for x = 1, W do
			local ch = at(x, y)
			if ch and isUpper(ch) then
				for _, d in { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } } do
					local n = at(x + d[1], y + d[2])
					if not n or not isUpper(n) then
						dist[key(x, y)] = 1
						table.insert(queue, key(x, y))
						break
					end
				end
			end
		end
	end
	local head = 1
	while head <= #queue do
		local k = queue[head]
		head += 1
		local x, y = k % 1000, k // 1000
		for _, d in { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } } do
			local nx, ny = x + d[1], y + d[2]
			local n = at(nx, ny)
			if n and isUpper(n) and not dist[key(nx, ny)] then
				dist[key(nx, ny)] = dist[k] + 1
				table.insert(queue, key(nx, ny))
			end
		end
	end

	local maxD = sprite.depth or 5
	local view = sprite.view or "side"

	-- Side-view bodies get an oval cross-section: thickest through the middle of each column,
	-- tapering to the back and belly, like a real fish seen from the front.
	local bodyTop: { [number]: number } = {}
	local bodyBottom: { [number]: number } = {}
	for x = 1, W do
		for y = 1, H do
			local ch = at(x, y)
			if ch and isUpper(ch) then
				bodyTop[x] = bodyTop[x] or y
				bodyBottom[x] = y
			end
		end
	end
	local roundCap = maxD + 6
	local function depthAt(x: number, y: number, ch: string): number
		local fixed = sprite.depthFor and sprite.depthFor[ch]
		if fixed then
			return fixed
		end
		if not isUpper(ch) then
			return 1
		end
		local byEdge = math.min(maxD, 2 * (dist[key(x, y)] or 1) + 1)
		if view ~= "side" or sprite.flat then
			return byEdge
		end
		local top, bottom = bodyTop[x], bodyBottom[x]
		local h = bottom - top + 1
		if h < 3 then
			return byEdge
		end
		local u = (y - (top + bottom) / 2) / (h / 2)
		local oval = h * 0.78 * math.sqrt(math.max(0.08, 1 - u * u))
		return math.clamp(math.floor(oval + 0.5), 2, roundCap)
	end

	local cx, cy = (W + 1) / 2, (H + 1) / 2

	-- Shading for a more realistic look: countershading (dark back, light belly, like real fish)
	-- and slightly darker outline pixels. Only plain colour letters are shaded.
	local SHADEABLE = { A = true, B = true, C = true, D = true, L = true }
	local colTop: { [number]: number } = {}
	local colBottom: { [number]: number } = {}
	for x = 1, W do
		for y = 1, H do
			local ch = at(x, y)
			if ch and isUpper(ch) then
				colTop[x] = colTop[x] or y
				colBottom[x] = y
			end
		end
	end
	local function shadeAt(x: number, y: number, ch: string): number
		if sprite.flat or not SHADEABLE[ch] then
			return 0
		end
		local level = 0
		if view ~= "top" then
			local top, bottom = colTop[x] or y, colBottom[x] or y
			local f = (y - top) / math.max(1, bottom - top)
			if f < 0.3 then
				level = -1
			elseif f > 0.72 then
				level = 1
			end
		end
		if (dist[key(x, y)] or 1) == 1 then
			level -= 1
		end
		return level
	end
	local function shaded(c: Color3, level: number): Color3
		if level <= -2 then
			return c:Lerp(Color3.new(0, 0, 0), 0.32)
		elseif level == -1 then
			return c:Lerp(Color3.new(0, 0, 0), 0.16)
		elseif level >= 1 then
			return c:Lerp(Color3.new(1, 1, 1), 0.18)
		end
		return c
	end

	for y = 1, H do
		local x = 1
		while x <= W do
			local ch = at(x, y)
			if not ch then
				x += 1
				continue
			end
			local d = depthAt(x, y, ch)
			local lvl = shadeAt(x, y, ch)
			local x1 = x
			while x1 + 1 <= W do
				local n = at(x1 + 1, y)
				if n == ch and depthAt(x1 + 1, y, n) == d and shadeAt(x1 + 1, y, n) == lvl then
					x1 += 1
				else
					break
				end
			end
			local len = x1 - x + 1
			local xs = (x + x1) / 2
			local size, pos
			if view == "front" then
				size = Vector3.new(len, 1, d) * vox
				pos = Vector3.new(-(xs - cx), cy - y, 0) * vox
			elseif view == "top" then
				size = Vector3.new(len, d, 1) * vox
				pos = Vector3.new(xs - cx, 0, y - cy) * vox
			else
				size = Vector3.new(d, 1, len) * vox
				pos = Vector3.new(0, cy - y, xs - cx) * vox
			end
			if ch == "E" or ch == "P" then
				-- eyes: the column itself is body-coloured, with thin eye caps on both outer faces
				-- (otherwise the eye would run straight through the head like a stripe)
				local bodyCh = nil
				for dx = 1, W do
					for _, xx in { x - dx, x1 + dx } do
						local n = at(xx, y)
						if n and isUpper(n) and n ~= "E" and n ~= "P" then
							bodyCh = n
							break
						end
					end
					if bodyCh then
						break
					end
				end
				local bodyColor = if bodyCh then shaded(colorOf(bodyCh), shadeAt(x, y, bodyCh)) else colorOf(ch)
				makePart(model, root, size, pos, bodyColor, { name = "Body" })
				local capT = 0.35
				for _, s in { -1, 1 } do
					local off = s * (d / 2 + capT / 2 - 0.1) * vox
					local capSize, capPos
					if view == "front" then
						capSize, capPos = Vector3.new(len, 1, capT) * vox, pos + Vector3.new(0, 0, off)
					elseif view == "top" then
						capSize, capPos = Vector3.new(len, capT, 1) * vox, pos + Vector3.new(0, off, 0)
					else
						capSize, capPos = Vector3.new(capT, 1, len) * vox, pos + Vector3.new(off, 0, 0)
					end
					makePart(model, root, capSize, capPos, colorOf(ch), styleOf(ch))
				end
			else
				makePart(model, root, size, pos, shaded(colorOf(ch), lvl), styleOf(ch))
			end
			x = x1 + 1
		end
	end

	-- Pectoral fins: side-view fish get a pair of fins sticking out of their sides behind the head,
	-- angled down and back, so they read as 3D from any angle. Long eels/serpents skip this.
	if view == "side" and not sprite.noFins and W <= H * 3.4 then
		local headX, tailX = W, 1
		for x = 1, W do
			if bodyTop[x] then
				headX = math.min(headX, x)
				tailX = math.max(tailX, x)
			end
		end
		local fx = headX + math.floor((tailX - headX) * 0.33 + 0.5)
		local top, bottom = bodyTop[fx], bodyBottom[fx]
		if top and bottom and bottom - top >= 2 then
			local h = bottom - top + 1
			local fy = math.floor(bottom - h * 0.3 + 0.5)
			local ch = at(fx, fy)
			local d = if ch and isUpper(ch) then depthAt(fx, fy, ch) else maxD
			-- fin colour: the sprite's most common fin letter, else a darker body colour
			local counts: { [string]: number } = {}
			local finCh, finCount = nil, 0
			for _, r in rows do
				for c in r:gmatch("%l") do
					counts[c] = (counts[c] or 0) + 1
					if counts[c] > finCount then
						finCh, finCount = c, counts[c]
					end
				end
			end
			local finColor = if finCh then colorOf(finCh) else shaded(colorOf("A"), -1)
			local scale = math.clamp(h / 8, 0.8, 2)
			for _, s in { -1, 1 } do
				local pos = Vector3.new(s * (d / 2 + 1.1 * scale), cy - fy, fx - cx + 0.8 * scale) * vox
				local rot = CFrame.Angles(math.rad(-12), s * math.rad(28), s * math.rad(-32))
				makePart(model, root, Vector3.new(2.6 * scale, 0.3, 3 * scale) * vox, pos, finColor, { name = "Fin", transparency = 0.12, rot = rot })
			end
		end
	end
end

--[[
	3D voxel volume. fn(i, j, k) returns a palette key (or nil for empty) for the voxel at
	grid coordinates i (x), j (y, bottom = 1), k (z). Each horizontal layer is greedily merged
	into rectangles of the same key. The grid is centred on the root horizontally and sits on
	top of it vertically (j = 1 is the bottom layer).
]]
function Voxel.volume(model: Model, root: BasePart, nx: number, ny: number, nz: number, vox: number, fn: (number, number, number) -> string?, palette: { [string]: Color3 }, styles: { [string]: Style }?)
	local cx, cz = (nx + 1) / 2, (nz + 1) / 2
	for j = 1, ny do
		local grid: { [number]: string } = {}
		for i = 1, nx do
			for k = 1, nz do
				local v = fn(i, j, k)
				if v then
					grid[k * 1000 + i] = v
				end
			end
		end
		local used: { [number]: boolean } = {}
		for k = 1, nz do
			for i = 1, nx do
				local v = grid[k * 1000 + i]
				if v and not used[k * 1000 + i] then
					local i1 = i
					while i1 + 1 <= nx and grid[k * 1000 + i1 + 1] == v and not used[k * 1000 + i1 + 1] do
						i1 += 1
					end
					local k1 = k
					while k1 + 1 <= nz do
						local ok = true
						for ii = i, i1 do
							local kk = (k1 + 1) * 1000 + ii
							if grid[kk] ~= v or used[kk] then
								ok = false
								break
							end
						end
						if not ok then
							break
						end
						k1 += 1
					end
					for kk = k, k1 do
						for ii = i, i1 do
							used[kk * 1000 + ii] = true
						end
					end
					local size = Vector3.new(i1 - i + 1, 1, k1 - k + 1) * vox
					local pos = Vector3.new((i + i1) / 2 - cx, j - 0.5, (k + k1) / 2 - cz) * vox
					makePart(model, root, size, pos, palette[v] or Color3.new(1, 0, 1), styles and styles[v])
				end
			end
		end
	end
end

return Voxel
