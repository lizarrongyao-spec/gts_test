
# Scope
During adbbootup in WindowsOS, some devices show WinUSB in device manage instead of ADB Interface, usually need to uninstall the WinUSB deiver manually and reinstall the adb driver for that device to recovery.
This tool can automatically remove WinUSB driver and rescan
---
# How to use this tool

1) Automatically remove all WinUSB and rescan: 

example:RemoveWinUSB.exe

2) Remove defined WinUSB by usbclassid and rescan:  

example:RemoveWinUSB.exe -c "USB\VID_05C6&PID_9060&MI_03\9&47F2D41&1&0003,USB\VID_05C6&PID_9060&MI_03\9&47F2D41&1&0004"
(if more than one WinUSB usbclassid, split them by ",")

To get the usbclassid:
`Devcon.exe listclass USBDevice`

---
# Deploy
Put RemoveWinUSB.exe and Devcon.exe in the same folder

