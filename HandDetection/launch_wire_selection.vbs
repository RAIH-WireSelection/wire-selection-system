Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

LaragonExe = "C:\laragon\laragon.exe"
If fso.FileExists(LaragonExe) Then
    WshShell.Run """" & LaragonExe & """", 1, False
End If

PythonwExe = "C:\HandDetection\.venv\Scripts\pythonw.exe"
ScriptPy = "C:\HandDetection\src\program.py"
WorkDir = "C:\HandDetection"

WshShell.CurrentDirectory = WorkDir
WshShell.Run """" & PythonwExe & """ """ & ScriptPy & """", 1, False
