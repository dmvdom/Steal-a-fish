-- Steal a Fish client entry point.
local Players = game:GetService("Players")
local StarterGui = game:GetService("StarterGui")

Players.LocalPlayer:WaitForChild("PlayerGui")
pcall(function()
	StarterGui:SetCoreGuiEnabled(Enum.CoreGuiType.Backpack, false)
end)

require(script.Title) -- title screen; first, so no other gui flashes up
require(script.Store)
require(script.Sfx) -- sound effects by name, button sounds, coins, splashes
require(script.Music) -- area music, chase / boss / title songs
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
require(script.EffectShow) -- effect sets worn by players: auras, wings, dragons, trails (game passes)
require(script.PassShop) -- Lagoon Store: passes, gem packs, emotes, radio, fireworks (store chat)
require(script.HatchPanel) -- Speed up / Hatch now with Seashells + hatchery tiers
require(script.EggLife) -- hatchery eggs breathe, kick, leak light and hop when ready
require(script.Sky) -- living sky: day cycle, aurora, glowing sea, lamps
require(script.ShopTips) -- how-it-works cards at the shops, shop tour
require(script.World)
require(script.Boats) -- sail your boat, GRAB with the claw (boats chat)
require(script.Reefs) -- swaying reefs, pulsing glow, box-mob fish schools (Living reefs chat)
require(script.AfkCinematic) -- AFK cinematic camera at your Big Tank (tank tiers chat)
require(script.Waves) -- looping surface waves rolling into the home beach (Living reefs chat)
require(script.BoatParts) -- creature boat parts swing while you sail
require(script.CaptainLocker) -- Captain's Locker: boat parts + outfits
require(script.SpinWheel) -- Daily Spin: wheel window, HUD button, beach wheel
require(script.BuildView) -- tycoon base: pieces drop in, pads, ghost ship, sky whale
require(script.Moments) -- grab / wake / chase / escape / caught moments, cash and rebirth celebrations
require(script.Keybinds) -- on-screen keybind list, ⌨ button / K to toggle
require(script.Settings) -- settings window: sound, calm mode, keybind list, tips
require(script.Ambience) -- palms sway, signs bob, fountain spray, gulls, buoys, jumping fish (lively world chat)
require(script.ShowPieces) -- moving parts of the leaderboards and the VIP Cabana, and its gate
require(script.LostSeaFx) -- The Lost Dimension: spores, snow, wisps, embers, lightning, planets, and its portal's progress sign
require(script.MysticPortal) -- the dragon gate: galaxy whirlpool, rune tablets that light up zone by zone, rings, mist
require(script.Dimension) -- The Lost Dimension: the gate opens (cutscene + gift), the arrival flight
require(script.DressingFx) -- flags, hammocks, lighthouse beam, campfire, bulbs (world dressing)
