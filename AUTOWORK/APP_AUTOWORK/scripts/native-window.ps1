param([Parameter(Mandatory)][int]$ProcessId,[ValidateSet('minimize','restore','close')][string]$Action)
$ErrorActionPreference='Stop'
$targetProcess=Get-Process -Id $ProcessId
if ($targetProcess.ProcessName -ne 'autowork-desktop') { throw 'O PID não é um AUTOWORK desktop de teste.' }
if ($Action -eq 'close') { if (-not $targetProcess.CloseMainWindow()) { throw 'Janela principal indisponível.' }; exit }
Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public static class AutoworkWindowTest { [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int command); }'
$targetProcess.Refresh()
if ($targetProcess.MainWindowHandle -eq [IntPtr]::Zero) { throw 'Janela principal não encontrada.' }
$command=if($Action -eq 'minimize'){6}else{9}
[AutoworkWindowTest]::ShowWindow($targetProcess.MainWindowHandle,$command) | Out-Null
