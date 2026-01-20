:START
echo off
set "ROOT_DIR=%USERPROFILE%"
cd %ROOT_DIR%\cte_test\utilities\Tools\DeviceCleanTool
%ROOT_DIR%\cte_test\utilities\Tools\DeviceCleanTool\DeviceCleanupCmd.exe "USB\VID_18D1&PID_4E11*" -s -n
%ROOT_DIR%\cte_test\utilities\Tools\DeviceCleanTool\DeviceCleanupCmd.exe "USB\VID_18D1&PID_901D*" -s -n
%ROOT_DIR%\cte_test\utilities\Tools\DeviceCleanTool\DeviceCleanupCmd.exe "USB\VID_18D1&PID_4EE0*" -s -n
%ROOT_DIR%\cte_test\utilities\Tools\DeviceCleanTool\DeviceCleanupCmd.exe "USB\VID_05C6&PID_901D*" -s -n
echo off
echo Complete
