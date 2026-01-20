"""
Methods to do general pixel dut measurements
"""
import os
import time
import yaml
import traceback
import threading
import subprocess
from typing import Dict, Any
from mars.context import station
from mars import conf
from cte_test.common.lib.toolkit.rf import defines as rf
from cte_test.common.lib.toolkit.rf.lte import defines as lte_def


class DesenseAggressorWBG:
  """
  Desense activities
  """

  def aggressor_wifi_on(self, test_data, method_params: Dict[str, str]) -> dict:
    """Turn aggressor on before Desense test
    Args:
      test_data: Mars PhaseData instance.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    status = 0
    dut = test_data.state['dut']
    dut.cmd('adb root')
    # Turn ON Display with White and the Max Brightness
    dut.cmd("adb shell settings put system screen_off_timeout 360000000")
    dut.cmd("adb shell /vendor/bin/factory/display color '#FFFFFF'")
    dut.cmd("adb shell /vendor/bin/factory/display backlight 255")
    # Continuously run PPG in HRM Mode
    ppg_cmd = ("start adb -s %s shell cmd /c /vendor/bin/sensors/ppgsensor "
               "-d 0 -n 1000 read") % test_data.dut_sn
    ppg = threading.Thread(target=self.adb_shell, args=(ppg_cmd,))
    ppg.start()
    # Continuously stream ALS data 1000 seconds
    als_cmd = ("start adb -s %s shell cmd /c /vendor/bin/sensors/pressuresensor "
               "-d 1000 value") % test_data.dut_sn
    als = threading.Thread(target=self.adb_shell, args=(als_cmd,))
    als.start()
    # Continuously record from the Mic ( not need to save to a file
    # just turn ON recording ) turn on 10000s
    mic_cmd = (("start adb -s %s shell cmd /c "
                "/vendor/bin/factory/audio_mic_record.sh "
                "-r 48000 -b 16 -t 100000 /data/tmp_recording.wav")
               % test_data.dut_sn)
    mic = threading.Thread(target=self.adb_shell, args=(mic_cmd,))
    mic.start()

    return {"aggressor_wifi_on": 0}

  def aggressor_wifi_off(self, test_data, method_params: Dict[str, str]) \
      -> dict:
    """Turn aggressor off after Desense test
    Args:
      test_data: Mars PhaseData instance.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    status = 0
    dut = test_data.state['dut']
    cmd_list = [
      "adb shell /vendor/bin/factory/display off",
      "adb shell /vendor/bin/factory/audio_mic_power_off.sh 0",
      "adb shell killall -s SIGINT sensor_test",
      "adb shell pkill -9 agmcap"
    ]
    for cmd in cmd_list:
      try:
        dut.cmd(cmd)
      except Exception as e:
        print(e)

    return {"aggressor_wifi_off": 0}

  def aggressor_lte_b4_on(self, test_data, method_params: Dict[str, str]) -> dict:
    """Turn aggressor on before Desense test
    Args:
      test_data: Mars PhaseData instance.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    status = 0
    dut = test_data.state['dut']
    dut.cmd('adb root')
    dut.rf.lte.setup()

    dut.rf.lte.set_band(4)
    dut.rf.lte.set_tx_channel(20175)
    dut.rf.lte.set_tx_paths('TX_MAIN')
    dut.rf.lte.set_tx_bandwidth('BW_10MHZ')
    dut.rf.lte.set_tx_active_resource_blocks(
      start_index=38, total_active_rbs=12
    )
    dut.rf.lte.set_tx_modulation('MOD_QPSK')
    dut.rf.lte.set_tx_power_level(rf.PowerLevel.MAX)
    dut.rf.lte.set_tx_waveform(lte_def.Waveform.PUSCH)
    dut.rf.lte.config()
    time.sleep(1)

    return {"aggressor_lte_b4_on": 0}

  def aggressor_lte_b13_on(self, test_data, method_params: Dict[str, str]) \
      -> dict:
    """Turn aggressor on before Desense test
    Args:
      test_data: Mars PhaseData instance.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    status = 0
    dut = test_data.state['dut']
    dut.cmd('adb root')
    dut.rf.lte.setup()
    dut.rf.lte.set_band(13)
    dut.rf.lte.set_tx_channel(23230)
    dut.rf.lte.set_tx_paths('TX_MAIN')
    dut.rf.lte.set_tx_bandwidth('BW_10MHZ')
    dut.rf.lte.set_tx_active_resource_blocks(
      start_index=38, total_active_rbs=12
    )
    dut.rf.lte.set_tx_modulation('MOD_QPSK')
    dut.rf.lte.set_tx_power_level(rf.PowerLevel.MAX)
    dut.rf.lte.set_tx_waveform(lte_def.Waveform.PUSCH)
    dut.rf.lte.config()
    time.sleep(1)

    return {"aggressor_lte_b13_on": 0}

  def aggressor_lte_b71_on(self, test_data, method_params: Dict[str, str]) \
      -> dict:
    """Turn aggressor on before Desense test
    Args:
      test_data: Mars PhaseData instance.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    status = 0
    dut = test_data.state['dut']
    dut.cmd('adb root')
    dut.rf.lte.setup()
    dut.rf.lte.set_band(71)
    dut.rf.lte.set_tx_channel(133297)
    dut.rf.lte.set_tx_paths('TX_MAIN')
    dut.rf.lte.set_tx_bandwidth('BW_10MHZ')
    dut.rf.lte.set_tx_active_resource_blocks(
      start_index=0, total_active_rbs=50
    )
    dut.rf.lte.set_tx_modulation('MOD_QPSK')
    dut.rf.lte.set_tx_power_level(rf.PowerLevel.MAX)
    dut.rf.lte.set_tx_waveform(lte_def.Waveform.PUSCH)
    dut.rf.lte.config()
    time.sleep(1)

    return {"aggressor_lte_b71_on": 0}

  def aggressor_lte_off(self, test_data, method_params: Dict[str, str]) -> dict:
    """Turn aggressor on before Desense test
    Args:
      test_data: Mars PhaseData instance.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    status = 0
    dut = test_data.state['dut']
    dut.cmd('adb root')

    try:
      dut.rf.lte.set_tx_paths(rf.RfPath.TX_MAIN.name)
      dut.rf.lte.set_tx_power_level(rf.PowerLevel.OFF)
      dut.rf.lte.config()
      time.sleep(1)
    except Exception as e:
      test_data.logger.info(e)

    return {"aggressor_lte_off": 0}

  def aggressor_gnss_on(self, test_data, method_params: Dict[str, str]) -> dict:
    """Turn aggressor on before Desense test
    Args:
      test_data: Mars PhaseData instance.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    dut = test_data.state['dut']
    # Turn ON Display with White and the Max Brightness
    dut.cmd("adb shell settings put system screen_off_timeout 360000000")
    dut.cmd("adb shell /vendor/bin/factory/display color '#FFFFFF'")
    dut.cmd("adb shell /vendor/bin/factory/display backlight 255")
    # Continuously run PPG in HRM Mode
    ppg_cmd = ("start adb -s %s shell cmd /c /vendor/bin/sensors/ppgsensor "
               "-d 0 -n 1000 read") % test_data.dut_sn
    ppg = threading.Thread(target=self.adb_shell, args=(ppg_cmd,))
    ppg.start()
    # Continuously stream ALS data 1000 seconds
    als_cmd = ("start adb -s %s shell cmd /c /vendor/bin/sensors/pressuresensor "
               "-d 1000 value") % test_data.dut_sn
    als = threading.Thread(target=self.adb_shell, args=(als_cmd,))
    als.start()
    # Continuously record from the Mic ( not need to save to a file
    # just turn ON recording ) turn on 10000s
    mic_cmd = (("start adb -s %s shell cmd /c "
                "/vendor/bin/factory/audio_mic_record.sh "
                "-r 48000 -b 16 -t 100000 /data/tmp_recording.wav")
               % test_data.dut_sn)
    mic = threading.Thread(target=self.adb_shell, args=(mic_cmd,))
    mic.start()

    return {"aggressor_gnss_on": 0}

  @staticmethod
  def adb_shell(cmd):
    """Adb shell to send command
    Args:
      cmd: adb command
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    res = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, encoding='utf-8')
    stdout, stderr = res.communicate()
    result = str([stdout, stderr])
    return result
