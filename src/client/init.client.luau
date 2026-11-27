-- Steal a Fish client entry point.
local Players = game:GetService("Players")
local StarterGui = game:GetService("StarterGui")

Players.LocalPlayer:WaitForChild("PlayerGui")
pcall(function()
	StarterGui:SetCoreGuiEnabled(Enum.CoreGuiType.Backpack, false)
end)

require(script.Store)
require(script.Hud)
require(script.Panels)
require(script.Effects)
require(script.Roll)
require(script.Animator)
require(script.Guardians)
require(script.BigTankView)
require(script.MiniGames)
require(script.World)
