--!strict
-- What makes one fish different from every other of its kind. The server gives each hatched fish a `look`, a
-- number that is saved with it; everything here follows from that number, so a fish looks the same in the
-- reveal, the tank, on cards and beside its owner, on every screen. Only looks: nothing here changes income.
--   markings   one of the patterns that assets/voxel/marks.py fitted to its skin (FishMarks), some of it left out
--   shade      a tint over the pixel picture, another one for the fins (needs FishSkins.Shade, see tinted)
--   build      a bit slimmer or rounder, longer or shorter fins
--   age        Huge and bigger ones carry barnacles; Titanic ones have glowing markings
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local FishSize = require(script.Parent.FishSize)
local FishSkins = require(script.Parent.FishSkins)

local rgb = Color3.fromRGB
local FishLook = {}

FishLook.MAX = 2 ^ 31 - 2

export type Look = {
	pattern: number?, -- nil = plain
	color: number, -- which of the kind's marking colours
	glow: boolean,
	keep: number, -- the share of the pattern that is there
	boxes: number, -- seed for which boxes those are
	body: Color3,
	fins: Color3,
	shade: string,
	wide: number,
	tall: number,
	fin: number,
	barnacles: number,
}

-- rows of FishMarks: { view, size, piece names, colours, patterns }
local marks: { [string]: any } = {}
for _, m in script.Parent:WaitForChild("FishMarks"):GetChildren() do
	for name, row in (require :: any)(m) do
		marks[name] = row
	end
end

local NAMES = { "Spotted", "Striped", "Racing Stripe", "Saddleback", "Freckled", "Masked", "Patchwork", "Chevron" }
local BARNACLES = 9
local PLAIN = Color3.new(1, 1, 1)
-- { name, tint of the body, tint of the fins }
local SHADES: { { any } } = {
	{ "", PLAIN, PLAIN },
	{ "", PLAIN, rgb(255, 178, 150) },
	{ "Sunset", rgb(255, 190, 140), rgb(255, 140, 110) },
	{ "Rosy", rgb(255, 176, 204), rgb(255, 130, 180) },
	{ "Minty", rgb(160, 255, 204), rgb(110, 255, 186) },
	{ "Frosty", rgb(168, 212, 255), rgb(120, 186, 255) },
	{ "Lilac", rgb(206, 172, 255), rgb(174, 130, 255) },
	{ "Midnight", rgb(118, 124, 178), rgb(90, 96, 164) },
	{ "Honey", rgb(255, 226, 124), rgb(255, 196, 70) },
}

function FishLook.new(rng: Random): number
	return rng:NextInteger(1, FishLook.MAX)
end

-- a saved number made safe
function FishLook.clean(value: any): number?
	if type(value) ~= "number" or value ~= value or value < 1 or value > FishLook.MAX then
		return nil
	end
	return math.floor(value)
end

-- for a fish that hatched before looks existed: always the same number for the same fish
function FishLook.of(text: string): number
	local h = 5381
	for i = 1, #text do
		h = (h * 33 + string.byte(text, i)) % FishLook.MAX
	end
	return h + 1
end

function FishLook.read(look: number, ratio: number?): Look
	local r = Random.new(look)
	local pattern: number? = r:NextInteger(1, #NAMES)
	if r:NextNumber() < 0.08 then
		pattern = nil
	end
	local color = r:NextInteger(1, 7)
	local glow = r:NextNumber() < 1 / 14
	local keep = r:NextNumber(0.62, 1)
	local boxes = r:NextInteger(1, 1e6)
	local shade = SHADES[r:NextInteger(1, #SHADES)]
	local tier = FishSize.tier(ratio).index
	return {
		pattern = pattern,
		color = color,
		glow = glow or tier >= 4,
		keep = keep,
		boxes = boxes,
		shade = shade[1],
		body = shade[2],
		fins = shade[3],
		wide = r:NextNumber(0.9, 1.14),
		tall = r:NextNumber(0.91, 1.12),
		fin = r:NextNumber(0.85, 1.3),
		barnacles = math.clamp((tier - 1) * 3, 0, 8),
	}
end

-- "Glowing Midnight Striped", or nil for a plain one
function FishLook.title(look: number?, ratio: number?): string?
	if not look then
		return nil
	end
	local l = FishLook.read(look, ratio)
	local words = {}
	if l.pattern and l.glow then
		table.insert(words, "Glowing")
	end
	if l.shade ~= "" then
		table.insert(words, l.shade)
	end
	if l.pattern then
		table.insert(words, NAMES[l.pattern])
	end
	return if #words > 0 then table.concat(words, " ") else nil
end

export type Mark = { piece: string, pos: Vector3, size: Vector3, color: Color3, glow: boolean }

local OUT = 0.4 -- how far a marking stands out of the skin, in voxels
local function read(row: any, index: number, r: Random?, keep: number, most: number, out: number, color: Color3, glow: boolean, list: { Mark })
	local text = row[5][index]
	local size = row[2]
	local long = math.max(size[1], size[2], size[3])
	local mid = Vector3.new(size[1], size[2], size[3]) / 2
	local n = 0
	for at = 1, #text, 7 do
		if n >= most then
			break
		end
		local g, i, j, a, b, lo, hi = string.byte(text, at, at + 6)
		if r and r:NextNumber() > keep then
			continue
		end
		g, i, j, a, b, lo, hi = g - 34, i - 35, j - 35, a - 35, b - 35, lo - 35, hi - 35
		local from, to
		if row[1] == "side" then -- right through the body: shows on both sides
			from, to = Vector3.new(lo - out, i, j), Vector3.new(hi + out, i + a, j + b)
		elseif row[1] == "top" then
			from, to = Vector3.new(i, lo, j), Vector3.new(i + a, hi + out, j + b)
		else
			from, to = Vector3.new(i, j, lo - out), Vector3.new(i + a, j + b, hi)
		end
		n += 1
		table.insert(list, { piece = row[3][g], pos = ((from + to) / 2 - mid) / long, size = (to - from) / long, color = color, glow = glow })
	end
end

-- The markings of one fish, in lengths of the fish from its middle (nose to -z). `most` = at most this many boxes.
function FishLook.marks(fishName: string, l: Look, most: number?): { Mark }
	local list: { Mark } = {}
	local row = marks[fishName]
	if not row then
		return list
	end
	local limit = most or 15
	if l.pattern then
		local color = Color3.fromHex(row[4][l.color])
		if l.glow then
			local h, s, v = color:ToHSV()
			color = Color3.fromHSV(h, math.max(s, 0.6), math.max(v, 0.85))
		end
		read(row, l.pattern, Random.new(l.boxes), l.keep, limit, OUT, color, l.glow, list)
	end
	if l.barnacles > 0 then
		read(row, BARNACLES, nil, 1, l.barnacles, 1.3, rgb(214, 205, 184), false, list)
	end
	return list
end

-- Colours one piece of a pixel fish. The picture can't be tinted by Part.Color, so the piece gets a copy of
-- FishSkins.Shade: a SurfaceAppearance with the same picture. Without that one the fish keeps its own colours.
function FishLook.tinted(part: BasePart, color: Color3)
	if color == PLAIN or part.Material == Enum.Material.Neon or part.Transparency > 0 or not FishSkins.isPixel(part) then
		return
	end
	local folder = ReplicatedStorage:FindFirstChild("FishSkins")
	local src = folder and folder:FindFirstChild("Shade")
	if src then
		local s = src:Clone() :: SurfaceAppearance
		s.Color = color
		s.Parent = part
	end
end

return FishLook
