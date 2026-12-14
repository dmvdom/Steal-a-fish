-- Part colours for the Blender kits (Roblox drops GLB material colours on upload).
-- Generated from assets/blender/Shopkeepers.blend and Fisherman.blend (first material's base colour
-- per mesh, in sRGB). KitColors.paint(model, kitName) colours a clone by part name.
local KitColors = {}

KitColors.kits = {
	ShopkeepersKit = {
		["BoatKeeper_Beak"] = Color3.fromRGB(255, 140, 20),
		["BoatKeeper_Belly"] = Color3.fromRGB(245, 245, 240),
		["BoatKeeper_Brass"] = Color3.fromRGB(240, 181, 57),
		["BoatKeeper_Eyes"] = Color3.fromRGB(18, 18, 30),
		["BoatKeeper_Feather"] = Color3.fromRGB(30, 34, 48),
		["BoatKeeper_Feet"] = Color3.fromRGB(255, 125, 20),
		["BoatKeeper_Grease"] = Color3.fromRGB(57, 57, 57),
		["BoatKeeper_Lens"] = Color3.fromRGB(121, 231, 255),
		["BoatKeeper_Overalls"] = Color3.fromRGB(55, 125, 205),
		["BoatKeeper_Belt"] = Color3.fromRGB(120, 75, 40),
		["BoatKeeper_Handle"] = Color3.fromRGB(220, 60, 50),
		["BoatKeeper_Cheek"] = Color3.fromRGB(255, 150, 170),
		["BoatKeeper_Rag"] = Color3.fromRGB(231, 68, 57),
		["BoatKeeper_Steel"] = Color3.fromRGB(191, 201, 211),
		["BoatKeeper_Strap"] = Color3.fromRGB(90, 57, 35),
		["DecorKeeper_Apron"] = Color3.fromRGB(250, 244, 233),
		["DecorKeeper_Cheek"] = Color3.fromRGB(250, 141, 141),
		["DecorKeeper_Dress"] = Color3.fromRGB(68, 191, 171),
		["DecorKeeper_Eyes"] = Color3.fromRGB(18, 18, 30),
		["DecorKeeper_Hair"] = Color3.fromRGB(255, 110, 131),
		["DecorKeeper_HairDark"] = Color3.fromRGB(216, 74, 105),
		["DecorKeeper_Lips"] = Color3.fromRGB(211, 68, 90),
		["DecorKeeper_Paint1"] = Color3.fromRGB(255, 121, 90),
		["DecorKeeper_Paint2"] = Color3.fromRGB(90, 201, 255),
		["DecorKeeper_Paint3"] = Color3.fromRGB(255, 216, 68),
		["DecorKeeper_Sandal"] = Color3.fromRGB(151, 100, 57),
		["DecorKeeper_Shell"] = Color3.fromRGB(250, 231, 240),
		["DecorKeeper_Skin"] = Color3.fromRGB(226, 171, 131),
		["DecorKeeper_Star"] = Color3.fromRGB(255, 191, 57),
		["DecorKeeper_Wood"] = Color3.fromRGB(171, 121, 74),
		["Fisherman_Beard"] = Color3.fromRGB(240, 240, 236),
		["Fisherman_Belt"] = Color3.fromRGB(95, 57, 30),
		["Fisherman_BootCuff"] = Color3.fromRGB(121, 79, 46),
		["Fisherman_Boots"] = Color3.fromRGB(35, 37, 46),
		["Fisherman_Brass"] = Color3.fromRGB(240, 181, 57),
		["Fisherman_Catch"] = Color3.fromRGB(255, 131, 57),
		["Fisherman_CatchFin"] = Color3.fromRGB(255, 201, 79),
		["Fisherman_Eyes"] = Color3.fromRGB(18, 18, 30),
		["Fisherman_Nose"] = Color3.fromRGB(221, 95, 79),
		["Fisherman_Patch"] = Color3.fromRGB(24, 24, 30),
		["Fisherman_Pipe"] = Color3.fromRGB(110, 63, 30),
		["Fisherman_Rope"] = Color3.fromRGB(226, 201, 151),
		["Fisherman_Shaft"] = Color3.fromRGB(131, 84, 46),
		["Fisherman_Skin"] = Color3.fromRGB(216, 151, 110),
		["Fisherman_Slicker"] = Color3.fromRGB(255, 197, 24),
		["Fisherman_SlickerDark"] = Color3.fromRGB(226, 151, 12),
		["Fisherman_Smoke"] = Color3.fromRGB(236, 240, 245),
		["Fisherman_Steel"] = Color3.fromRGB(201, 211, 221),
		["Fisherman_Trousers"] = Color3.fromRGB(41, 57, 95),
		["GemKeeper_Beard"] = Color3.fromRGB(236, 236, 231),
		["GemKeeper_Boots"] = Color3.fromRGB(52, 57, 68),
		["GemKeeper_Catch"] = Color3.fromRGB(255, 151, 57),
		["GemKeeper_Coat"] = Color3.fromRGB(255, 206, 46),
		["GemKeeper_Eyes"] = Color3.fromRGB(18, 18, 30),
		["GemKeeper_Hat"] = Color3.fromRGB(255, 206, 46),
		["GemKeeper_Line"] = Color3.fromRGB(226, 201, 151),
		["GemKeeper_Overalls"] = Color3.fromRGB(57, 95, 161),
		["GemKeeper_Rod"] = Color3.fromRGB(121, 79, 46),
		["GemKeeper_Skin"] = Color3.fromRGB(240, 191, 151),
		["VipKeeper_Bow"] = Color3.fromRGB(201, 24, 57),
		["VipKeeper_Eyes"] = Color3.fromRGB(18, 18, 30),
		["VipKeeper_Gold"] = Color3.fromRGB(255, 201, 57),
		["VipKeeper_Hat"] = Color3.fromRGB(18, 18, 30),
		["VipKeeper_Hide"] = Color3.fromRGB(151, 105, 90),
		["VipKeeper_HideLight"] = Color3.fromRGB(191, 151, 131),
		["VipKeeper_Lens"] = Color3.fromRGB(201, 240, 255),
		["VipKeeper_Shirt"] = Color3.fromRGB(250, 250, 250),
		["VipKeeper_Tusk"] = Color3.fromRGB(250, 245, 226),
		["VipKeeper_Tux"] = Color3.fromRGB(24, 24, 41),
		["VipKeeper_Whisker"] = Color3.fromRGB(110, 74, 57),
	},
	FishermanKit = {
		["AwningRed"] = Color3.fromRGB(236, 84, 74),
		["AwningWhite"] = Color3.fromRGB(250, 244, 233),
		["Beard"] = Color3.fromRGB(236, 236, 231),
		["Boots"] = Color3.fromRGB(52, 57, 68),
		["Brass"] = Color3.fromRGB(240, 181, 57),
		["Catch"] = Color3.fromRGB(255, 151, 57),
		["Coat"] = Color3.fromRGB(255, 206, 46),
		["Eyes"] = Color3.fromRGB(24, 24, 35),
		["FishBlue"] = Color3.fromRGB(68, 151, 231),
		["FishOrange"] = Color3.fromRGB(255, 151, 57),
		["Flipper"] = Color3.fromRGB(57, 201, 171),
		["Hat"] = Color3.fromRGB(255, 206, 46),
		["Ice"] = Color3.fromRGB(201, 236, 250),
		["Line"] = Color3.fromRGB(226, 201, 151),
		["Net"] = Color3.fromRGB(90, 161, 151),
		["Overalls"] = Color3.fromRGB(57, 95, 161),
		["Rod"] = Color3.fromRGB(121, 79, 46),
		["Rope"] = Color3.fromRGB(226, 201, 151),
		["SignBoard"] = Color3.fromRGB(35, 90, 151),
		["Skin"] = Color3.fromRGB(240, 191, 151),
		["Wood"] = Color3.fromRGB(191, 141, 90),
		["WoodDark"] = Color3.fromRGB(131, 90, 52),
	},
}

function KitColors.paint(model: Instance, kit: string)
	local t = KitColors.kits[kit]
	if not t then
		return
	end
	for _, p in model:GetDescendants() do
		if p:IsA("BasePart") then
			local c = t[p.Name]
			if c then
				p.Color = c
				p.Material = Enum.Material.SmoothPlastic
				if p.Name:match("Lens$") or p.Name:match("Smoke$") then
					p.Transparency = 0.4
				end
			end
		end
	end
end

return KitColors
