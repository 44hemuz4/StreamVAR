Option Explicit
Dim shell, fso, folder, launcher, check, code, command, q
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = folder
q = Chr(34)
check = " -c " & q & "import tkinter,sys; assert sys.version_info >= (3,10)" & q
launcher = "pyw -3"
code = RunHidden(launcher & check)
If code <> 0 Then
    launcher = "pythonw"
    code = RunHidden(launcher & check)
End If
If code <> 0 Then
    launcher = "py -3"
    code = RunHidden(launcher & check)
End If
If code <> 0 Then
    launcher = "python"
    code = RunHidden(launcher & check)
End If
If code <> 0 Then
    MsgBox "Python 3.10+ with Tkinter is required. Install Python for Windows and try again.", 16, "Stream VAR"
    WScript.Quit 1
End If
command = launcher & " " & q & fso.BuildPath(folder, "app.py") & q
If WScript.Arguments.Count > 0 Then
    If WScript.Arguments(0) = "--tray" Then command = command & " --tray"
End If
code = RunHidden(command)
If code <> 0 Then
    MsgBox "Stream VAR could not start or closed with an error. Check streamvar.log in the application folder.", 16, "Stream VAR"
End If
WScript.Quit code

Function RunHidden(cmd)
    Dim result
    On Error Resume Next
    Err.Clear
    result = shell.Run(cmd, 0, True)
    If Err.Number <> 0 Then result = 1
    Err.Clear
    On Error GoTo 0
    RunHidden = result
End Function
