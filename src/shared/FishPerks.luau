-- Fish perks and tank themes.
--   * Perk: a few special fish give one small boost while FOLLOWED (equipped, max 3). Values grow
--     with rarity, and the same perk from two fish adds up only to its cap, so it's never pay-to-win.
--   * Theme: some rare fish restyle the Big Tank (water tint, glow, particles, badge) while they're
--     IN it. The rarest one wins (ties: higher income). Bought skins keep their frame and props,
--     and players can turn the theme off (profile.fishTheme == false).
-- The server is authoritative (Net.perks / PerkService); clients only read this for labels.
local FishPerks = {}

local RARITY_INDEX = { Common = 1, Uncommon = 2, Rare = 3, Epic = 4, Legendary = 5, Mythic = 6, Secret = 7 }
FishPerks.RARITY_INDEX = RARITY_INDEX

-- values: Epic / Legendary / Mythic / Secret (lower rarities use the Epic value)
FishPerks.Types = {
	speed = { label = "Boat Speed", icon = "⚡", values = { 0.04, 0.06, 0.08, 0.12 }, cap = 0.20, fmt = "+%d%% boat speed" },
	cash = { label = "Tank Cash", icon = "💰", values = { 0.05, 0.08, 0.12, 0.20 }, cap = 0.30, fmt = "+%d%% tank cash" },
	hatch = { label = "Fast Hatch", icon = "🥚", values = { 0.05, 0.10, 0.15, 0.20 }, cap = 0.30, fmt = "-%d%% hatch time" },
	claw = { label = "Claw Reach", icon = "🦀", values = { 0.10, 0.15, 0.20, 0.30 }, cap = 0.40, fmt = "+%d%% claw reach" },
	stealth = { label = "Stealth", icon = "💤", values = { 0.10, 0.15, 0.20, 0.30 }, cap = 0.40, fmt = "Guardians wake %d%% slower" },
	shells = { label = "Shell Luck", icon = "🐚", values = { 0.10, 0.15, 0.20, 0.30 }, cap = 0.40, fmt = "+%d%% bonus Seashell chance" },
	shield = { label = "Shield", icon = "🛡", values = { 1, 1.5, 2, 3 }, cap = 3, fmt = "%ss shield when caught", secs = true },
}
FishPerks.ORDER = { "speed", "cash", "hatch", "claw", "stealth", "shells", "shield" }
FishPerks.SHIELD_COOLDOWN = 60

FishPerks.ByFish = {
	-- speed
	["Sawfish"] = "speed", ["Nova Hammerhead"] = "speed", ["Comet Narwhal"] = "speed", ["Thunder Ray"] = "speed", ["Phantom Megalodon"] = "speed",
	-- cash
	["Giant Grouper"] = "cash", ["Golden Arowana"] = "cash", ["Jade Leviathan"] = "cash", ["Golden Kraken"] = "cash",
	-- hatch
	["Dumbo Octopus"] = "hatch", ["Coelacanth"] = "hatch", ["Tidal Phoenix Fish"] = "hatch", ["Big Bang Whale"] = "hatch",
	-- claw
	["Crystal Crab"] = "claw", ["Spider Crab King"] = "claw", ["Giant Squid"] = "claw", ["Storm Kraken"] = "claw", ["Kraken"] = "claw",
	-- stealth
	["Black Hole Eel"] = "stealth", ["Ghost Shark"] = "stealth", ["Barreleye"] = "stealth", ["Abyssal Dragonfish"] = "stealth", ["Abyssal Titan"] = "stealth",
	-- shells
	["Manta Ray"] = "shells", ["Constellation Manta"] = "shells", ["Sea Unicorn"] = "shells", ["Rainbow Leviathan"] = "shells",
	-- shield
	["Electric Eel"] = "shield", ["Electric Ray"] = "shield", ["Hydra Serpent"] = "shield", ["Megalodon"] = "shield",
}

-- Tank themes: colours as {r,g,b}. water = glass tint, glow = light, sparkle = particle colour.
FishPerks.Themes = {
	Lava = { label = "Lava Tank", water = { 255, 120, 60 }, glow = { 255, 110, 30 }, sparkle = { 255, 180, 60 }, sand = { 70, 25, 15 } },
	Cosmic = { label = "Cosmic Tank", water = { 120, 90, 220 }, glow = { 190, 120, 255 }, sparkle = { 255, 255, 255 }, sand = { 30, 20, 60 } },
	Crystal = { label = "Crystal Tank", water = { 190, 245, 255 }, glow = { 150, 230, 255 }, sparkle = { 220, 250, 255 }, sand = { 200, 235, 250 } },
	Storm = { label = "Storm Tank", water = { 90, 120, 170 }, glow = { 130, 230, 255 }, sparkle = { 255, 245, 120 }, sand = { 60, 70, 90 } },
	Golden = { label = "Golden Tank", water = { 255, 220, 120 }, glow = { 255, 200, 60 }, sparkle = { 255, 230, 120 }, sand = { 230, 180, 70 } },
	Ghost = { label = "Ghost Tank", water = { 210, 235, 245 }, glow = { 140, 230, 255 }, sparkle = { 200, 255, 255 }, sand = { 150, 170, 185 } },
}

FishPerks.ThemeByFish = {
	["Lava Eel"] = "Lava", ["Solar Leviathan"] = "Lava",
	["Galaxy Whale"] = "Cosmic", ["Star Kraken"] = "Cosmic", ["Celestial Dragon"] = "Cosmic", ["Eye of the Void"] = "Cosmic",
	["Crystal Whale"] = "Crystal",
	["Thunder Ray"] = "Storm", ["Storm Kraken"] = "Storm",
	["Golden Kraken"] = "Golden", ["Golden Arowana"] = "Golden",
	["Ghost Shark"] = "Ghost", ["Phantom Megalodon"] = "Ghost",
}

-- The value one fish of this rarity gives for its perk.
function FishPerks.valueFor(kind: string, rarity: string?): number
	local t = FishPerks.Types[kind]
	local i = math.clamp((RARITY_INDEX[rarity or ""] or 4) - 3, 1, 4)
	return t.values[i]
end

-- (kind, value) for a fish spec, or nil.
function FishPerks.of(spec): (string?, number?)
	local kind = spec and FishPerks.ByFish[spec.name]
	if not kind then
		return nil, nil
	end
	return kind, FishPerks.valueFor(kind, spec.rarity)
end

function FishPerks.describe(kind: string, value: number): string
	local t = FishPerks.Types[kind]
	if t.secs then
		return t.icon .. " " .. string.format(t.fmt, tostring(value))
	end
	return t.icon .. " " .. string.format(t.fmt, math.floor(value * 100 + 0.5))
end

-- One-line perk text for a fish spec (cards / reveal), or nil.
function FishPerks.label(spec): string?
	local kind, value = FishPerks.of(spec)
	if not kind then
		return nil
	end
	return FishPerks.describe(kind, value :: number)
end

-- Theme label for a fish spec, or nil.
function FishPerks.themeLabel(spec): string?
	local theme = spec and FishPerks.ThemeByFish[spec.name]
	return theme and ("🎨 " .. FishPerks.Themes[theme].label) or nil
end

-- Totals from a list of fish specs (the followed fish), each capped.
function FishPerks.total(specs: { any }): { [string]: number }
	local out = {}
	for _, spec in specs do
		local kind, value = FishPerks.of(spec)
		if kind then
			out[kind] = math.min((out[kind] or 0) + value, FishPerks.Types[kind].cap)
		end
	end
	return out
end

-- Winning theme from a list of fish specs (the tank's fish): rarest, then highest income.
function FishPerks.themeOf(specs: { any }): string?
	local best, bestR, bestI = nil, -1, -1
	for _, spec in specs do
		local theme = FishPerks.ThemeByFish[spec.name]
		if theme then
			local r = RARITY_INDEX[spec.rarity] or 0
			local inc = spec.income or 0
			if r > bestR or (r == bestR and inc > bestI) then
				best, bestR, bestI = theme, r, inc
			end
		end
	end
	return best
end

return FishPerks
