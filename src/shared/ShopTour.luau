-- Every small shop: who runs it, where it stands and how to use it. Read by
--   client/ShopTips: the "how it works" card when you first walk up to one, and the goal ribbon and
--     arrows of the shop tour
--   server/ShopTourService: opening a stand marks it as learned (profile.shopTour[id]); finishing the
--     tour stops pays REWARD Seashells, once
-- id = the attribute Opens of the stand's prompt. `ids` lists stand ids in the order of the tour.
local HubLayout = require(script.Parent.HubLayout)

local ShopTour = {}

ShopTour.REWARD = 15
ShopTour.NEAR = 20 -- studs: how close the card appears

export type Stand = { id: string, keeper: string, shop: string, glyph: string, color: Color3, at: Vector3, why: string, lines: { string } }

local function spot(name: string): Vector3
	return (HubLayout.spots[name] :: CFrame).Position
end

local rgb = Color3.fromRGB
ShopTour.Stands = {
	{
		id = "Shop", keeper = "Old Salt", shop = "Seashell Shop", glyph = "💎", color = rgb(80, 180, 235), at = spot("GemHut"),
		why = "upgrades and potions",
		lines = { "Spend cash on more hatcheries, a bigger tank and faster hatching.", "Seashells buy potions that boost you for a while." },
	},
	{
		id = "Decor", keeper = "Marina", shop = "Decor Shop", glyph = "🎨", color = rgb(255, 130, 150), at = spot("DecorHut"),
		why = "decorations for your base",
		lines = { "Buy a decoration here. It goes into your Decor storage.", "Then go to your base and use the Decorate button to place it." },
	},
	{
		id = "Fisherman", keeper = "Old Barnacle", shop = "Tackle & Trinkets", glyph = "🎣", color = rgb(255, 170, 60), at = spot("FishermanStall"),
		why = "gear that makes your boat faster",
		lines = { "Swimming gear makes your boat faster. Wear one piece at a time.", "A faster boat gets away from bigger guardians." },
	},
	{
		id = "Rivet", keeper = "Rivet", shop = "Boat Garage", glyph = "🔧", color = rgb(70, 190, 210), at = spot("RivetStand"),
		why = "boat parts and paint",
		lines = { "Play to unlock boat parts, then tap Put on. Parts boost your boat.", "Pick a colour in the Paint tab, then press Set Sail." },
	},
	{
		id = "Sail", keeper = "Boat Dock", shop = "Set sail", glyph = "⛵", color = rgb(60, 200, 170), at = Vector3.new(14, 0, 16),
		why = "hop into your boat",
		lines = { "Set Sail puts you in your boat. Walking into the sea does too.", "Stop over an egg, press GRAB, then sail home fast!" },
	},
	-- not part of the tour: these only have a card
	{
		id = "SellFish", keeper = "Captain Gulp", shop = "Bait & Bubbles", glyph = "🐟", color = rgb(90, 170, 230), at = Vector3.new(-208, 0, 76),
		why = "sell spare fish",
		lines = { "Sell fish you don't need for cash.", "Lock your favourites first, so you never sell them by mistake." },
	},
	{
		id = "Smoothies", keeper = "Sandy", shop = "Salty Seahorse", glyph = "🍹", color = rgb(255, 130, 110), at = Vector3.new(205, 0, 76),
		why = "potions",
		lines = { "Every smoothie is a potion: it boosts you for a while.", "They cost Seashells you found or earned." },
	},
} :: { Stand }

ShopTour.Tour = { "Shop", "Decor", "Fisherman", "Rivet", "Sail" }
ShopTour.ById = {} :: { [string]: Stand }
for _, s in ShopTour.Stands do
	ShopTour.ById[s.id] = s
end

-- how many tour stops are done, and the next one (nil when finished)
function ShopTour.progress(done: { [string]: any }?): (number, Stand?)
	local n, nextStop = 0, nil :: Stand?
	for _, id in ShopTour.Tour do
		if done and done[id] then
			n += 1
		elseif not nextStop then
			nextStop = ShopTour.ById[id]
		end
	end
	return n, nextStop
end

return ShopTour
