-- Boat paint (Config.BoatSkins): recolours a boat's Hull / Trim / Accent parts. Used by the server for
-- real boats (BoatService) and by the client for the previews in Rivet's garage (CaptainLocker).
local Config = require(script.Parent.Config)

local BoatPaint = {}

local PARTS = { Hull = true, Trim = true, Accent = true }

-- Remembers each part's own look, so switching back to Classic restores it.
function BoatPaint.apply(model: Model, skinId: string?)
	local def: any = Config.BoatSkins.Defs[skinId or ""] or Config.BoatSkins.Defs[Config.BoatSkins.DEFAULT]
	for _, p in model:GetDescendants() do
		if p:IsA("BasePart") and PARTS[p.Name] and not p:FindFirstAncestor("ClawCrane") then
			if p:GetAttribute("BaseColor") == nil then
				p:SetAttribute("BaseColor", p.Color)
				p:SetAttribute("BaseMaterial", p.Material.Name)
			end
			p.Color = def[p.Name] or p:GetAttribute("BaseColor")
			p.Material = (Enum.Material :: any)[def[p.Name .. "Material"] or p:GetAttribute("BaseMaterial")]
		end
	end
end

return BoatPaint
