Option Explicit
Dim filesystem, shell, root, python
Set filesystem = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
root = filesystem.GetParentFolderName(WScript.ScriptFullName)
python = filesystem.BuildPath(root, "python\pythonw.exe")
shell.Run Chr(34) & python & Chr(34) & " -m yys tray", 0, False
