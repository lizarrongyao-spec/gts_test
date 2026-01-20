#!/bin/sh

# charge control helper: < on | off | shutdown >
# Run as root, on target.
#
# on: disable input_suspend and chg_suspend both.
# off: disable input_suspend, enable chg_suspend. This will stop charging, battery current shall see 0, while charger remains active, system power is taken from USB bus.
# shutdown: enable input_suspend and chg_suspend both. This will totally stop the charger, hence battery will be in discharging state and system power is take from battery so the rest of battery metrics may use to estimate energy consumption.

function usage() {
  echo "Usage:"
  echo "$0 < on | off | shutdown >"
}

# If unexpected number of args, return usage
if [[ "$#" -eq 0 ]]
then
  usage
  exit 1
fi

if [[ "$1" == "on" ]] ; then
  echo 0 > /d/google_charger/input_suspend
  echo 0 > /d/google_charger/chg_suspend
elif [[ "$1" == "off" ]] ; then
  echo 0 > /d/google_charger/input_suspend
  echo 1 > /d/google_charger/chg_suspend
elif [[ "$1" == "shutdown" ]] ; then
  echo 1 > /d/google_charger/input_suspend
  echo 1 > /d/google_charger/chg_suspend
else
  usage
  exit 1
fi

sleep 0.5
i=0

echo charger stop level $(cat /sys/devices/platform/soc/soc:google,charger/charge_stop_level), BATT level $(cat /sys/class/power_supply/battery/capacity), BATT voltage $(cat /sys/class/power_supply/battery/voltage_now)
echo input_suspend $(cat /d/google_charger/input_suspend), chg_suspend $(cat /d/google_charger/chg_suspend)

# Check settings take effect before leaving
if [[ "$(cat /d/google_charger/input_suspend)" == "0" ]] && [[ "$(cat /d/google_charger/chg_suspend)" == "0" ]]; then

  if [[ "$(cat /sys/devices/platform/soc/soc:google,charger/charge_stop_level)" -eq "$(cat /sys/class/power_supply/battery/capacity)" ]] ; then
    #echo "Battery Full, wait 5 seconds for battery current_now >=0"
    while [[ "$(cat /sys/class/power_supply/battery/current_now)" -lt 0 ]] && [[ "${i}" != "10" ]]; do i=$(($i+1)); sleep 0.5; done

  elif [[ "$(cat /sys/devices/platform/soc/soc:google,charger/charge_stop_level)" -lt "$(cat /sys/class/power_supply/battery/capacity)" ]] ; then
    #echo "Battery over charge, wait 5 seconds for battery current_now <0"
    while [[ "$(cat /sys/class/power_supply/battery/current_now)" -ge 0 ]] && [[ "${i}" != "10" ]]; do i=$(($i+1)); sleep 0.5; done

  else
    #echo "Battery not Full, wait 5 seconds for battery current_now >0"
    while [[ "$(cat /sys/class/power_supply/battery/current_now)" -le "0" ]] && [[ "${i}" != "10" ]]; do i=$(($i+1)); sleep 0.5; done
  fi

elif [[ "$(cat /d/google_charger/input_suspend)" == "0" ]] && [[ "$(cat /d/google_charger/chg_suspend)" == "1" ]]; then
  #echo "wait 5 seconds for battery current_now 0"
  while [[ "$(cat /sys/class/power_supply/battery/current_now)" != "0" ]] && [[ "${i}" != "10" ]]; do i=$(($i+1)); sleep 0.5; done

else
  #echo "wait 5 seconds for battery current_now <0"
  while [[ "$(cat /sys/class/power_supply/battery/current_now)" -ge 0 ]] && [[ "${i}" != "10" ]]; do i=$(($i+1)); sleep 0.5; done
fi

echo USB current_now $(cat /sys/class/power_supply/usb/current_now)
echo Battery current_now $(cat /sys/class/power_supply/battery/current_now)

