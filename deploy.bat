@ECHO ON
REM Define variables
SET DESTINATION=%USERPROFILE%\cte_test
SET BACKUP=%USERPROFILE%\cte_test_backup

REM Terminate all test processes
START /wait %USERPROFILE%\Mars\controller.exe --terminate
TASKKILL /F /IM adb.exe /T > NUL 2>&1

@REM REM install CTE common code
@REM START /wait python -m pip install --upgrade --force-reinstall --no-index --find-links=file:./wheels/ --require-hashes -r ./requirements.txt
@REM IF ERRORLEVEL 1 EXIT /b 1

REM Check if backup directory exists
IF EXIST %BACKUP% (
  REM echo === Clean up backup ===
  del /F /Q %BACKUP%\*.*
) ELSE (
  REM echo === Backup folder does not exist, create it. ===
  MKDIR %BACKUP% > NUL 2>&1
)

REM Check if destination directory exists
IF EXIST %DESTINATION% (
  REM echo === Backup current contents in destination ===
  xcopy %DESTINATION% %BACKUP% /K/E/Y/C/I/H > nul 2>&1
) ELSE (
  REM echo === Destination folder does not exist, create it. ===
  MKDIR %DESTINATION% > NUL 2>&1
)

REM Clear all files in DESTINATION
REM echo === Clean up destination ===
rd /s /q %DESTINATION%

REM Copy files to destination
REM echo === Copy assets to destination ===
xcopy . %DESTINATION% /K/E/Y/C/I/H > nul 2>&1

REM Copy files from backup
xcopy %BACKUP%\config\cte_common_driver.yaml %DESTINATION%\config\ /K/E/Y/C/I/H > nul 2>&1
xcopy %BACKUP%\config\path_loss %DESTINATION%\config\path_loss /K/E/Y/C/I/H > nul 2>&1
xcopy %BACKUP%\config\secondary_yaml\FATP_RF_CELL_WBG.yaml %DESTINATION%\config\secondary_yaml /K/E/Y/C/I/H > nul 2>&1

REM deploy mars preferences
xcopy %DESTINATION%\test_config_spec\ %USERPROFILE%\.mars_preference\ /K/E/Y/C/I/H > nul 2>&1

REM print files to track
cd %DESTINATION%
dir /s /b *.yaml *.csv *.json *.py *.bat | findstr /V "path_loss" | findstr /V "secondary_yaml" | findstr /V "rf_connector_map"
cd %~dp0
