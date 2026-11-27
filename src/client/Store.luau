-- Client-side copy of the player's state, kept in sync by the server's State remote.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Remotes = ReplicatedStorage:WaitForChild("Remotes")

local Store = {}
Store.Remotes = Remotes
Store.state = nil :: any
Store.timeOffset = 0

local changed = Instance.new("BindableEvent")
Store.Changed = changed.Event

Remotes:WaitForChild("State").OnClientEvent:Connect(function(state)
	Store.state = state
	Store.timeOffset = state.serverTime - os.time()
	changed:Fire(state)
end)

function Store.serverNow(): number
	return os.time() + Store.timeOffset
end

function Store.request(action: string, ...: any)
	Remotes.Request:FireServer(action, ...)
end

function Store.onChanged(cb: (any) -> ())
	if Store.state then
		task.spawn(cb, Store.state)
	end
	return Store.Changed:Connect(cb)
end

Store.request("Sync")

return Store
