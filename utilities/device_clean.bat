@ECHO OFF
SET DEVICEID="%1"
SET DEVICEID=%DEVICEID:&=^&%
:: BatchGotAdmin (Run as Admin code starts)
REM --> Check for permissions
>nul 2>&1 "%SYSTEMROOT%\system32\cacls.exe" "%SYSTEMROOT%\system32\config\system"
REM --> If error flag set, we do not have admin.
IF '%errorlevel%' NEQ '0' (
ECHO Requesting administrative privileges...
GOTO UACPrompt
) ELSE ( GOTO gotAdmin )
:UACPrompt
SET SCRIPT="%temp%\getadmin_%2.vbs"
ECHO Set UAC = CreateObject^("Shell.Application"^) > %SCRIPT%
ECHO UAC.ShellExecute "%~s0", %DEVICEID%, "", "runas", 2 >> %SCRIPT%
%SCRIPT%
exit /B
:gotAdmin
pushd "%CD%"
CD /D "%~dp0"
:: BatchGotAdmin (Run as Admin code ends)
:: Your codes should start from the following line
ECHO Deleting drivers...
ECHO "%DEVICEID%"
pnputil /remove-device "%DEVICEID%"