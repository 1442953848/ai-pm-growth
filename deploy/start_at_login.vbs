Set shell = CreateObject("WScript.Shell")
pm2 = shell.ExpandEnvironmentStrings("%APPDATA%") & "\npm\pm2.cmd"
shell.Run """" & pm2 & """ resurrect", 0, False
