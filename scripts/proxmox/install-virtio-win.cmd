@echo off
rem Helper for an already-installed Windows guest.
rem Put this file on a small ISO with a stable drive letter, attach it together
rem with virtio-win.iso, and run the .cmd file from that helper ISO.
setlocal
set "HERE=%~d0"
set "VIRTIO="
for %%D in (C D E F G H I J K L M N O P Q R S T U V W X Y Z) do (
  if exist "%%D:\virtio-win-guest-tools.exe" set "VIRTIO=%%D:"
)
echo start %DATE% %TIME% > C:\virtio-setup-cmd.log
echo helper=%HERE% >> C:\virtio-setup-cmd.log
if "%VIRTIO%"=="" (
  echo virtio_not_found >> C:\virtio-setup-cmd.log
  exit /b 2
)
echo virtio=%VIRTIO% >> C:\virtio-setup-cmd.log
"%VIRTIO%\virtio-win-guest-tools.exe" /s /qn /norestart >> C:\virtio-setup-cmd.log 2>&1
echo exit=%ERRORLEVEL% >> C:\virtio-setup-cmd.log
endlocal
