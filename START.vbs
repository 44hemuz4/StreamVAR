Option Explicit
Dim shell, fso, folder, launcher, check, code, command, q, venvPython, venvPythonW, glassCheck, fallback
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
glassCheck = " -c " & q & "from PIL import Image,ImageFilter" & q
fallback = False
If RunHidden(launcher & glassCheck) <> 0 Then
    venvPython = fso.BuildPath(folder, ".venv\Scripts\python.exe")
    venvPythonW = fso.BuildPath(folder, ".venv\Scripts\pythonw.exe")
    If Not fso.FileExists(venvPython) Then
        code = RunHidden(launcher & " -m venv " & q & fso.BuildPath(folder, ".venv") & q)
    End If
    If fso.FileExists(venvPython) And fso.FileExists(venvPythonW) Then
        If RunHidden(q & venvPython & q & glassCheck) <> 0 Then
            code = RunHidden(q & venvPython & q & " -m pip install --disable-pip-version-check --timeout 15 --retries 1 " & q & "Pillow>=11.3,<14" & q)
        End If
        If RunHidden(q & venvPython & q & glassCheck) = 0 Then
            launcher = q & venvPythonW & q
        Else
            fallback = True
        End If
    Else
        fallback = True
    End If
End If
command = launcher & " " & q & fso.BuildPath(folder, "app.py") & q
If fallback Then command = command & " --no-glass"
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
