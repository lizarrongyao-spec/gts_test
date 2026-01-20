@ECHO ON

REM Define variables
SET TEMP_DIR=_tmp
SET CONFIG_DIR=config
SET MARS_CONFIG_CALLBACK_DIR=mars_config_callback
SET STATION_BUILD_LIB_DIR=station_build_lib
SET STATION_DRIVERS_DIR=station_drivers
SET STATION_RUN_LIB_DIR=station_run_lib
SET TEST_CONFIG_SPEC_DIR=test_config_spec
SET UTILITIES_DIR=utilities
SET WHEELS_DIR=wheels
SET TEMP_ZIP=build.zip
SET ASSET_BUILD_NUMBER_FILE=asset_build_number.txt
SET ASSET_PROJECT_NAME_FILE=asset_project_name.txt
SET ASSET_STATION_NAME_FILE=asset_station_name.txt
SET ASSET_CODE_VERSION_FILE=asset_code_version.txt

REM Appoint Python version and install pip
SET PATH=C:\Python310;C:\Python310\Scripts;%PATH%

REM Create a temp folder for build.
MKDIR %TEMP_DIR%

REM Export the KOKORO_BUILD_NUMBER to file
IF DEFINED KOKORO_BUILD_NUMBER (
   echo %KOKORO_BUILD_NUMBER% > %ASSET_BUILD_NUMBER_FILE%
) ELSE (
   echo UNKNOWN > %ASSET_BUILD_NUMBER_FILE%
)
copy %ASSET_BUILD_NUMBER_FILE% %TEMP_DIR%

REM Export the ASSET_PROJECT_NAME to file
IF DEFINED ASSET_PROJECT_NAME (
   echo %ASSET_PROJECT_NAME% > %ASSET_PROJECT_NAME_FILE%
) ELSE (
   echo UNKNOWN > %ASSET_PROJECT_NAME_FILE%
)
copy %ASSET_PROJECT_NAME_FILE% %TEMP_DIR%

REM Export the ASSET_STATION_NAME to file
IF DEFINED ASSET_STATION_NAME (
   echo %ASSET_STATION_NAME% > %ASSET_STATION_NAME_FILE%
) ELSE (
   echo UNKNOWN > %ASSET_STATION_NAME_FILE%
)
copy %ASSET_STATION_NAME_FILE% %TEMP_DIR%

REM Export the ASSET_CODE_VERSION to file
IF DEFINED ASSET_CODE_VERSION (
   echo %ASSET_CODE_VERSION% > %ASSET_CODE_VERSION_FILE%
) ELSE (
   echo UNKNOWN > %ASSET_CODE_VERSION_FILE%
)
copy %ASSET_CODE_VERSION_FILE% %TEMP_DIR%

REM Copy files
COPY mars_entry.py %TEMP_DIR%
COPY dragonfly_logger.py %TEMP_DIR%
COPY deploy.bat %TEMP_DIR%
REM COPY SHA_CONFIG %TEMP_DIR%

REM Copy the wheel folder
REM xcopy %WHEELS_DIR% %TEMP_DIR%\%WHEELS_DIR% /K/E/Y/C/I/H
xcopy %WHEELS_DIR%\requirements.txt %TEMP_DIR% /K/E/Y/C/I/H

REM Copy the config folder
xcopy %CONFIG_DIR% %TEMP_DIR%\%CONFIG_DIR% /K/E/Y/C/I/H

REM Copy the mars config callback folder
xcopy %MARS_CONFIG_CALLBACK_DIR% %TEMP_DIR%\%MARS_CONFIG_CALLBACK_DIR% /K/E/Y/C/I/H

REM Copy the station build lib folder
xcopy %STATION_BUILD_LIB_DIR% %TEMP_DIR%\%STATION_BUILD_LIB_DIR% /K/E/Y/C/I/H

REM Copy the station drivers folder
xcopy %STATION_DRIVERS_DIR% %TEMP_DIR%\%STATION_DRIVERS_DIR% /K/E/Y/C/I/H

REM Copy the station run lib folder
xcopy %STATION_RUN_LIB_DIR% %TEMP_DIR%\%STATION_RUN_LIB_DIR% /K/E/Y/C/I/H

REM Copy the test config spec folder
xcopy %TEST_CONFIG_SPEC_DIR%\%ASSET_PROJECT_NAME% %TEMP_DIR%\%TEST_CONFIG_SPEC_DIR% /K/E/Y/C/I/H

REM Copy the utilities folder
xcopy %UTILITIES_DIR% %TEMP_DIR%\%UTILITIES_DIR% /K/E/Y/C/I/H

python %CTEPIP%/cte_pip.py download -r %WHEELS_DIR%/requirements.txt --use-deprecated=legacy-resolver --prefer-binary --dest %TEMP_DIR%/%WHEELS_DIR%

REM Compress dest to the zip
cd %TEMP_DIR%
7z a -r ../%TEMP_ZIP% *

REM Remove the temp folder for build.
cd ..
rd /s /q %TEMP_DIR%
