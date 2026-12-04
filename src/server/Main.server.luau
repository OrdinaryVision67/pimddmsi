local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Version = require(ReplicatedStorage:WaitForChild("EclipseEgg"):WaitForChild("Version"))

print(`[EclipseEgg] server loaded via Rojo: {Version.Name} v{Version.Version}`)
