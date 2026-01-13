' Script VBS per executar Streamlit sense mostrar la consola
' Només s'obrirà el navegador amb localhost

Set WshShell = CreateObject("WScript.Shell")

' Obtenir el directori on està aquest script
strPath = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)

' Executar EXECUTAR.bat de forma oculta (WindowStyle = 0)
' 0 = Finestra oculta
' 1 = Finestra normal
' WaitOnReturn = False per no esperar que acabi
WshShell.Run """" & strPath & "\EXECUTAR.bat""", 0, False

' Esperar 3 segons perquè Streamlit s'iniciï
WScript.Sleep 3000

' Obrir el navegador amb localhost:8501
WshShell.Run "http://localhost:8501", 1, False
