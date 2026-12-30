Option Explicit
Dim shell, fso, args, desktop, path, link
Set args = WScript.Arguments
If args.Count <> 4 Then WScript.Quit 2
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
desktop = shell.SpecialFolders("Desktop")
If Len(desktop) = 0 Or Not fso.FolderExists(desktop) Then WScript.Quit 3
path = fso.BuildPath(desktop, "StreamVAR.lnk")
Set link = shell.CreateShortcut(path)
link.TargetPath = args(0)
link.Arguments = args(1)
link.WorkingDirectory = args(2)
link.IconLocation = args(3) & ",0"
link.Description = "StreamVAR - OBS replay"
link.Save
If Not fso.FileExists(path) Then WScript.Quit 4
WScript.Quit 0
