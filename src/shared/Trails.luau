-- Swim trails (cosmetic only): a Trail behind the player, bought with Seashells (bought or
-- earned) and worn one at a time. Server: Trails.server.luau. Client: shop rows in Panels.
local rgb = Color3.fromRGB
local Trails = {}

Trails.Order = { "Bubbles", "Glitter", "Ink", "Aurora" }
Trails.Defs = {
	Bubbles = { name = "Bubble Trail", glyph = "🫧", gems = 80, colors = { rgb(200, 240, 255), rgb(120, 200, 255) }, light = 0.3 },
	Glitter = { name = "Glitter Trail", glyph = "✨", gems = 150, colors = { rgb(255, 235, 140), rgb(255, 150, 220) }, light = 0.7 },
	Ink = { name = "Squid Ink Trail", glyph = "🦑", gems = 200, colors = { rgb(60, 40, 90), rgb(20, 20, 30) }, light = 0 },
	Aurora = { name = "Aurora Trail", glyph = "🌈", gems = 300, colors = { rgb(90, 255, 200), rgb(140, 120, 255), rgb(255, 120, 200) }, light = 1 },
}
Trails.COOLDOWN = 0.5

function Trails.sequence(def): ColorSequence
	local kps = {}
	for i, c in def.colors do
		table.insert(kps, ColorSequenceKeypoint.new((i - 1) / math.max(1, #def.colors - 1), c))
	end
	return ColorSequence.new(kps)
end

return Trails
