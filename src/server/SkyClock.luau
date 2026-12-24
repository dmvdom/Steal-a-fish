-- Sky clock (server): says when this server's day began, so everyone in it sees the same sky.
-- Two Workspace attributes: SkyStart (a workspace:GetServerTimeNow() time, the start of the cycle) and
-- SkyLength (seconds in a day). Clients do the rest (client/Sky.luau, colours in shared/Look.luau).
local Look = require(game.ReplicatedStorage.Shared.Look)

local SkyClock = {}

workspace:SetAttribute("SkyLength", Look.CYCLE)
-- wound forward so a new server opens on a bright day
workspace:SetAttribute("SkyStart", workspace:GetServerTimeNow() - Look.START_AT * Look.CYCLE)

-- For server code that cares about the time: where the day is (0..1), and 0 = day .. 1 = night.
function SkyClock.phase(): number
	return Look.phase(workspace:GetServerTimeNow())
end

function SkyClock.night(): number
	return Look.sample(SkyClock.phase()).Night
end

return SkyClock
