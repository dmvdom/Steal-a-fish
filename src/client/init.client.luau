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
require(script.FishPerksUi) -- fish perks: HUD row, perk banner after a hatch, shield glow (perks chat)
require(script.Animator)
require(script.Guardians)
require(script.BigTankView)
require(script.DecorClient)
require(script.MiniGames)
require(script.Lobby) -- Shell Square: fountain egg spin + odds wall pictures (mini-games chat)
require(script.BossMob) -- boss box-mobs over the greybox bodies, the dark trench (mini-games chat)
require(script.PassShop) -- Lagoon Store: passes, gem packs, emotes, radio, fireworks (store chat)
require(script.HatchPanel) -- Speed up / Hatch now with Seashells + hatchery tiers
require(script.World)
require(script.Boats) -- sail your boat, GRAB with the claw (boats chat)
require(script.Reefs) -- swaying reefs, pulsing glow, box-mob fish schools (Living reefs chat)
require(script.AfkCinematic) -- AFK cinematic camera at your Big Tank (tank tiers chat)
require(script.Waves) -- looping surface waves rolling into the home beach (Living reefs chat)
require(script.BoatParts) -- creature boat parts swing while you sail
require(script.CaptainLocker) -- Captain's Locker: boat parts + outfits
require(script.BuildView) -- tycoon base: pieces drop in, pads, ghost ship, sky whale
require(script.Keybinds) -- on-screen keybind list, ⌨ button / K to toggle
require(script.Ambience) -- palms sway, signs bob, fountain spray, gulls, buoys, jumping fish (lively world chat)
