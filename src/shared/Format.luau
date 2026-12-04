--!strict
-- Number and time formatting helpers.
local Format = {}

local SUFFIXES = { "", "K", "M", "B", "T", "Qa", "Qi", "Sx", "Sp", "Oc", "No", "Dc" }

function Format.short(n: number): string
	if n ~= n then
		return "0"
	end
	local neg = n < 0
	n = math.abs(n)
	local i = 1
	while n >= 1000 and i < #SUFFIXES do
		n /= 1000
		i += 1
	end
	local s
	if i == 1 then
		s = if n % 1 == 0 then tostring(math.floor(n)) else string.format("%.1f", n)
	elseif n >= 100 then
		s = string.format("%d", math.floor(n))
	else
		s = string.format("%.1f", math.floor(n * 10) / 10)
	end
	s = s:gsub("%.0$", "")
	return (if neg then "-" else "") .. s .. SUFFIXES[i]
end

function Format.cash(n: number): string
	return "$" .. Format.short(n)
end

function Format.odds(chance: number): string
	if chance <= 0 then
		return "1 in ???"
	end
	return "1 in " .. Format.short(math.max(1, math.floor(1 / chance + 0.5)))
end

function Format.time(seconds: number): string
	seconds = math.max(0, math.floor(seconds))
	local s = seconds % 60
	if seconds >= 3600 then
		return string.format("%d:%02d:%02d", math.floor(seconds / 3600), math.floor(seconds / 60) % 60, s)
	end
	return string.format("%d:%02d", math.floor(seconds / 60), s)
end

-- "3h 20m", "45m", "30s": a rough duration for labels.
function Format.duration(seconds: number): string
	seconds = math.max(0, math.floor(seconds))
	if seconds >= 3600 then
		local m = math.floor(seconds / 60) % 60
		return math.floor(seconds / 3600) .. "h" .. (if m > 0 then " " .. m .. "m" else "")
	elseif seconds >= 60 then
		return math.floor(seconds / 60 + 0.5) .. "m"
	end
	return seconds .. "s"
end

return Format
