"""
Methods to do general pixel dut measurements
"""
import os
import time
import yaml
import copy
import traceback
import threading
import subprocess
import station_build_lib
import station_run_lib
from typing import Dict, Any
from mars.context import station
from mars import conf
from cte_test.rf.test_phases.cellular.utils import rf_path_map


def get_unknown_versions():
  """Get DUT versions info parameters all set to Unknown.

  Return:
    Dictionary of version/model info set to Unknown.
  """
  version_info = {}
  version_info['product'] = 'Unknown'
  version_info['model'] = 'Unknown'
  version_info['sub_model'] = 'Unknown'
  version_info['sku'] = 'Unknown'
  version_info['fw_version'] = 'Unknown'
  version_info['build number'] = 'Unknown'
  version_info['hardware version'] = 'Unknown'
  version_info['chip version'] = 'Unknown'
  return version_info


def get_unknown_cdt_hwid():
  """Get DUT cdt hwid info parameters all set to Unknown.

  Return:
    Dictionary of version/model info set to Unknown.
  """
  cdt_info = {}
  cdt_info['platform'] = 'Unknown'
  cdt_info['product'] = 'Unknown'
  cdt_info['stage'] = 'Unknown'
  cdt_info['major'] = 'Unknown'
  cdt_info['minor'] = 'Unknown'
  cdt_info['variant'] = 'Unknown'
  cdt_info['modem_sku'] = 'Unknown'
  cdt_info['modem_hw'] = 'Unknown'
  cdt_info['rf_sub'] = 'Unknown'
  cdt_info['rfid'] = 'Unknown'
  return cdt_info


def versions(dut):
  """Get version and model info of the DUT.

  Return:
    Dictionary of version/model info retrieved from the DUT

  Raises:
    AdbError:  Any command error that occurred.
  """
  version_info = {}
  try:
    resp_info = dut.shell('adb shell getprop ro.bootimage.build.id')
    responses = resp_info.stdout.splitlines()

    if responses:
      version_info['fw_version'] = responses[0]

  except Exception as error:  # pylint: disable=broad-except
    if str(error).find('not found') >= 0:
      version_info = get_unknown_versions()
    else:
      raise error
  return version_info


def sku_id(test_data):
  """Get sku info of the DUT.

  Return:
    Dictionary of cdt/hw info retrieved from the DUT

  Raises:
    AdbError:  Any command error that occurred.
  """
  test_mode = station.config.station_mode.lower()
  region = None

  test_data.logger.info(f'Test mode is {test_mode}')

  if test_mode != "local":
    dut_id = test_data.state['dut_id']
    test_data.logger.info(f'dut_id is {dut_id}')
    dut_data = {'dut_id': dut_id}
    result = test_data.SendRecvDataSFC(data_type='GET_DUT_DATA',
                                       data=dut_data)
    test_data.logger.info(f'Shopfloor download result is {result}')
    if result and 'region' in result:
      region = result['region']
  else:
    region = 'TEST_AT_LOCAL_MODE'

  test_data.state['region'] = region

  return region


def pathloss_sku(test_data, sku = ''):
  """Get sku info of the DUT.

  Return:
    Dictionary of cdt/hw info retrieved from the DUT

  Raises:
    AdbError:  Any command error that occurred.
  """
  dut = None
  sn = ''

  # Create parent DUT driver if not passed in
  # Temp solution for separate the sku for pathloss
  if dut is None:
    slot = test_data.async_dut_index
    test_data.logger.info('Getting ADB comm interface for DUT slot %s...',
                          slot)
    adb_comm = station_run_lib.adb_manager.get_comm(
      slot=slot, timeout=30, logger=test_data.logger
    )
    test_data.logger.info(
      'Creating parent DUT driver which is Android type...')
    from cte_test.common.dut import android
    dut = android.AndroidDut(adb_comm=adb_comm, logger=test_data.logger)
    sn = dut.get_sn()
    test_data.logger.info('Device serial number = %s', sn)
    test_data.state['dut_id'] = str(sn)
    test_data.state['dut'] = dut

  if len(sn) == 14:
    sku_symbol = sn[9]
    if sku_symbol == 'W':
      sku = 'WIFI'
    elif sku_symbol == 'L':
      sku = 'LTE'

  test_data.logger.info(f'Sku is {sku}')
  if sku not in ['LTE', 'WIFI']:
    raise ValueError(f'The sku {sku} is not support')

  previous_sku = ''
  slot = test_data.async_dut_index.strip()
  path_manager = rf_path_map.RfPathHelper.rf_path_managers.get(slot, None)
  test_mode = station.config.station_mode.lower()
  if path_manager is None:
    test_data.logger.info('path_manager is None')
    station_loss_file = station_build_lib.station_loss_file
    estimated_loss_file = station_build_lib.estimated_loss_file
    test_data.logger.info(f'Station loss file is {station_loss_file}')
    for s in ['LTE', 'WIFI']:
      if s in station_loss_file:
        previous_sku = s
        break
    test_data.logger.info(f'Previous sku is {previous_sku}')

    if sku not in station_loss_file:
      station_loss_file = station_loss_file.replace(
        f'_{previous_sku}_', f'_{sku}_'
      )
      test_data.logger.info(f'New station loss file is {station_loss_file}')
      estimated_loss_file = estimated_loss_file.replace(
        f'_{previous_sku}_', f'_{sku}_'
      )
    return station_loss_file, estimated_loss_file

  station_loss_file = path_manager.station_loss_file
  station_loss_file = station_loss_file.current_file
  test_data.logger.info(f'Station loss file is {station_loss_file}')
  estimated_loss_file = station_build_lib.estimated_loss_file
  estimated_loss_file = estimated_loss_file.replace(
    f'_<slot>', f'_{slot}'
  )

  for s in ['LTE', 'WIFI']:
    if s in station_loss_file:
      previous_sku = s
      break
  test_data.logger.info(f'Previous sku is {previous_sku}')

  if test_mode == 'calibration':
    station_loss_file = station_loss_file.replace(
      f'_{previous_sku}_', f'_{sku}_'
    )
    station_loss_file = station_loss_file.replace(
      'estimate_rf_path_loss', 'station_rf_path_loss_normal'
    )
    test_data.logger.info(f'New station loss file is {station_loss_file}')
    test_data.state['station_path_loss_file_path'] = station_loss_file

  if sku not in station_loss_file:
    station_loss_file = station_loss_file.replace(
      f'_{previous_sku}_', f'_{sku}_'
    )
    test_data.logger.info(f'New station loss file is {station_loss_file}')
    estimated_loss_file = estimated_loss_file.replace(
      f'_{previous_sku}_', f'_{sku}_'
    )

    if path_manager and test_mode != 'calibration':
      path_manager.load_path_loss_file(station_loss_file)
      rf_path_map.RfPathHelper.rf_path_managers[slot] = path_manager
      test_data.state['path_manager'] = path_manager
      test_data.logger.info('New station loss file updated')

  return station_loss_file, estimated_loss_file


def get_battery_level(dut):
  """
  Get device battery level percentage.

  Returns:
    Device battery level in percent.  None if could not get the battery level.
  """
  battery_level = 100
  resp_info = dut.shell(
      'adb shell cat /sys/class/power_supply/battery/capacity'
  )
  adb_responses = resp_info.stdout.splitlines()
  if adb_responses is not None and len(adb_responses) > 0:
    for adb_response in adb_responses:
      if adb_response.isnumeric():
        battery_level = float(adb_response)
        break
  return battery_level


def get_adc_dump(dut):
  """
  Get adc dumps value.

  Returns:
    adc dumps results.
  """
  adc_dumps = {}
  resp_info = dut.shell('adb shell /vendor/bin/factory/adcdump')
  adb_responses = resp_info.stdout.splitlines()
  if adb_responses is not None and len(adb_responses) > 0:
    for adb_response in adb_responses:
      results = adb_response.split(':')
      if len(results) > 1:
        meas = results[0].strip()
        value = results[1].strip()
        if 'id' in meas:
          adc_dumps[meas] = value
          continue
        if value.isnumeric() and 'temperature' in meas:
          adc_dumps[meas] = float(value) / 1E3
        else:
          adc_dumps[meas] = float(value) / 1E6

  return adc_dumps


class DUTInfo:
  """Reads the information from pixel device.

  Notes: The method in this class is not only used by mars test planner but
  also be called by the setup and teardown function in mars_config_callback.

  The queried information from device would also be stored into test_data.state.
  This can help us save the time.
  """

  _DUT_INFO_KEYWORD = 'dut_info'
  _SKU_MAP = {
    'LTE': 0,
    'WIFI': 1
  }
  # this is the return key we can use in measurement plan
  SKU = 'sku'
  FW_VERSION = 'fw_version'
  BATTERY_LEVEL = 'battery_level'
  BATTERY_VOLTAGE = 'battery_voltage'
  PA_TEMPERATURE = 'pa_temperature'
  LTE_TUNE_CODE = 'lte_tune_code'
  LTE_TUNE_CODE_NTN = 'lte_tune_code_ntn'
  NB_IOT_TUNE_CODE = 'nb_iot_tune_code'

  # pylint: disable=unused-argument
  def read_version(self, test_data, method_params: Dict[str, str]
                   ) -> Dict[str, Any]:
    """Read the version from device.

    Args:
      test_data: Mars PhaseData instance.
      method_params: method parameters from mars test planner.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    dut_info_result = {}
    if test_data.state.get(self._DUT_INFO_KEYWORD) is not None:
      dut_info_result.update(test_data.state[self._DUT_INFO_KEYWORD])
    else:
      test_data.state[self._DUT_INFO_KEYWORD] = {}

    if self.FW_VERSION not in dut_info_result:
      dut = test_data.state['dut']
      raw_info = versions(dut)
      dut_info_result[self.FW_VERSION] = raw_info[self.FW_VERSION]
      test_data.state[self._DUT_INFO_KEYWORD].update(dut_info_result)
      test_data.SetMetadata(sw_ver=dut_info_result[self.FW_VERSION])

    return dut_info_result

  # pylint: disable=unused-argument
  def read_sku(self, test_data, method_params: Dict[str, str]
               ) -> Dict[str, Any]:
    """Reads the sku and report it.

    Args:
      test_data: Mars PhaseData instance.
      method_params: method parameters from mars test planner.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    dut_info_result = {}
    if test_data.state.get(self._DUT_INFO_KEYWORD) is not None:
      dut_info_result.update(test_data.state[self._DUT_INFO_KEYWORD])
    else:
      test_data.state[self._DUT_INFO_KEYWORD] = {}

    if self.SKU not in dut_info_result:
      if 'region' in test_data.state:
        sku = test_data.state['region']
      else:
        sku = sku_id(test_data)

      if sku is not None:
        dut_info_result[self.SKU] = sku
        test_data.state[self._DUT_INFO_KEYWORD][self.SKU] = sku

    return dut_info_result

  # pylint: disable=unused-argument
  def read_battery_level(self, test_data, method_params: Dict[str, str]
                         ) -> Dict[str, Any]:
    """Reads the sku and report it.

    Args:
      test_data: Mars PhaseData instance.
      method_params: method parameters from mars test planner.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    dut_info_result = {}
    # loads the battery level from test_data.state if exist
    if test_data.state.get(self._DUT_INFO_KEYWORD) is not None:
      dut_info_result.update(test_data.state[self._DUT_INFO_KEYWORD])
    else:
      test_data.state[self._DUT_INFO_KEYWORD] = {}

    if self.BATTERY_LEVEL not in dut_info_result:
      dut = test_data.state['dut']
      battery_level = get_battery_level(dut)
      dut_info_result[self.BATTERY_LEVEL] = battery_level
      test_data.state[
        self._DUT_INFO_KEYWORD][self.BATTERY_LEVEL] = battery_level

    return dut_info_result

  # pylint: disable=unused-argument
  def read_adc_dump(self, test_data, method_params: Dict[str, str]
                    ) -> Dict[str, Any]:
    """Reads the adc dump and report it.

    Args:
      test_data: Mars PhaseData instance.
      method_params: method parameters from mars test planner.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    dut_info_result = {}
    # loads the battery level from test_data.state if exist
    if test_data.state.get(self._DUT_INFO_KEYWORD) is not None:
      dut_info_result.update(test_data.state[self._DUT_INFO_KEYWORD])
    else:
      test_data.state[self._DUT_INFO_KEYWORD] = {}

    if self.PA_TEMPERATURE not in dut_info_result:
      dut = test_data.state['dut']
      adc_dumps = get_adc_dump(dut)
      pa_temperature = adc_dumps[self.PA_TEMPERATURE]
      battery_voltage = adc_dumps[self.BATTERY_VOLTAGE]
      dut_info_result[self.PA_TEMPERATURE] = pa_temperature
      dut_info_result[self.BATTERY_VOLTAGE] = battery_voltage
      test_data.state[
        self._DUT_INFO_KEYWORD][self.PA_TEMPERATURE] = pa_temperature
      test_data.state[
        self._DUT_INFO_KEYWORD][self.BATTERY_VOLTAGE] = battery_voltage

    return dut_info_result

  # pylint: disable=unused-argument
  def set_lte_tune_code(self, test_data, method_params: Dict[str, str]
                         ) -> Dict[str, Any]:
    """Reads the sku and report it.

    Args:
      test_data: Mars PhaseData instance.
      method_params: method parameters from mars test planner.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    dut_info_result = {}
    # loads the battery level from test_data.state if exist
    if test_data.state.get(self._DUT_INFO_KEYWORD) is not None:
      dut_info_result.update(test_data.state[self._DUT_INFO_KEYWORD])
    else:
      test_data.state[self._DUT_INFO_KEYWORD] = {}

    if self.LTE_TUNE_CODE not in dut_info_result:
      dut = test_data.state['dut']
      try:
        rf_ctrl = dut.rf.nb_iot.rf_ctrl
        config = rf_ctrl.antenna_tune_code_config
        config['slave_id'] = 2
        print(config)
      except Exception as e:
        print(e)
      dut_info_result[self.LTE_TUNE_CODE] = 0
      test_data.state[
        self._DUT_INFO_KEYWORD][self.LTE_TUNE_CODE] = 0

    return dut_info_result

  # pylint: disable=unused-argument
  def set_lte_tune_code_ntn(self, test_data, method_params: Dict[str, str]
                         ) -> Dict[str, Any]:
    """Reads the sku and report it.

    Args:
      test_data: Mars PhaseData instance.
      method_params: method parameters from mars test planner.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    dut_info_result = {}
    if test_data.state.get(self._DUT_INFO_KEYWORD) is not None:
      dut_info_result.update(test_data.state[self._DUT_INFO_KEYWORD])
    else:
      test_data.state[self._DUT_INFO_KEYWORD] = {}

    if self.LTE_TUNE_CODE_NTN not in dut_info_result:
      dut = test_data.state['dut']
      try:
        device_config = test_data.device_config
        test_data.logger.info(f'Device config is {device_config}')
        test_data.logger.info(f'Tunecode address will set to 7')
        rf_ctrl = dut.rf.nb_iot.rf_ctrl
        config = rf_ctrl.antenna_tune_code_config
        config['slave_id'] = 7
        print(config)
      except Exception as e:
        print(e)
      dut_info_result[self.LTE_TUNE_CODE_NTN] = 0
      test_data.state[
        self._DUT_INFO_KEYWORD][self.LTE_TUNE_CODE_NTN] = 0

    return dut_info_result

  # pylint: disable=unused-argument
  def set_nb_iot_tune_code(self, test_data, method_params: Dict[str, str]
                         ) -> Dict[str, Any]:
    """Reads the sku and report it.

    Args:
      test_data: Mars PhaseData instance.
      method_params: method parameters from mars test planner.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    dut_info_result = {}
    # loads the battery level from test_data.state if exist
    if test_data.state.get(self._DUT_INFO_KEYWORD) is not None:
      dut_info_result.update(test_data.state[self._DUT_INFO_KEYWORD])
    else:
      test_data.state[self._DUT_INFO_KEYWORD] = {}

    if self.NB_IOT_TUNE_CODE not in dut_info_result:
      dut = test_data.state['dut']
      try:
        rf_ctrl = dut.rf.nb_iot.rf_ctrl
        config = rf_ctrl.antenna_tune_code_config
        config['slave_id'] = 7
        print(config)
      except Exception as e:
        print(e)
      dut_info_result[self.NB_IOT_TUNE_CODE] = 0
      test_data.state[
        self._DUT_INFO_KEYWORD][self.NB_IOT_TUNE_CODE] = 0

    return dut_info_result


class DUTOperation:
  """Put some general action for device.
  """

  def reboot(self, test_data, method_params: Dict[str, str]
             ) -> bool:
    """Reboot the device with software commands.

    Args:
      test_data: Mars PhaseData instance.
      method_params: method parameters from mars test planner.
    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    dut = test_data.state['dut']
    wait_for_reboot = method_params.get('wait_for_reboot', 'yes')
    wait_for_response = method_params.get('wait_for_response', 'yes')
    wait_for_response_timeout = float(method_params.get(
        'wait_for_response_timeout', 10))

    if wait_for_response.lower() == 'no':
      dut.cmd_start('reboot')
    else:
      dut.cmd('reboot')

    if wait_for_reboot.lower() != 'no':
      dut.cmd('wait-for-device', timeout=wait_for_response_timeout)

    return True


class DesenseAggressor:
  """
  Desense activities
  """

  def aggressor_on(self, test_data, method_params: Dict[str, str]) -> dict:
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
    ppg = threading.Thread(target=self.adb_shell, args=(ppg_cmd, ))
    ppg.start()
    # Continuously stream ALS data 1000 seconds
    als_cmd = ("start adb -s %s shell cmd /c /vendor/bin/sensors/pressuresensor "
               "-d 1000 value") % test_data.dut_sn
    als = threading.Thread(target=self.adb_shell, args=(als_cmd, ))
    als.start()

    # skip mic aggressor for nb-iot
    phase_name = test_data.phase_name.lower()
    if 'nb_iot' in phase_name:
      return {"aggressor_on": 0}

    # Continuously record from the Mic ( not need to save to a file
    # just turn ON recording ) turn on 10000s
    mic_cmd = (("start adb -s %s shell cmd /c "
                "/vendor/bin/factory/audio_mic_record.sh "
               "-r 48000 -b 16 -t 100000 /data/tmp_recording.wav")
               % test_data.dut_sn)
    mic = threading.Thread(target=self.adb_shell, args=(mic_cmd, ))
    mic.start()

    return {"aggressor_on": 0}

  def aggressor_off(self, test_data, method_params: Dict[str, str]) -> dict:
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

    return {"aggressor_off": 0}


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


class RunIF:

  # check device sku to determine different test phase
  def check_sku(self, test_data, method_params) -> bool:
    sku_run_if = method_params.get('SKU')
    sku_sfc = test_data.state.get('region', 'NA')
    test_data.logger.info(f'Region is {sku_sfc}')
    result = sku_run_if.__contains__(sku_sfc)

    return result


class DeviceClean:

  def clean_driver(self, logger, async_index):
    qd_wan = False
    qd_com = False
    qd_usb = False
    qd_data = False
    qd_control = False
    adb_interface = False
    batch = f'{os.path.expanduser("~/cte_test")}/{conf.device_clean_batch}'
    if not os.path.isfile(batch):
      raise KeyError(f'The batch file {batch} is not exist')
    # Clear device driver, need administrator privilege
    try:
      output, err = subprocess.Popen(
        ['pnputil', '/enum-devices', '/disconnected'],
        stdout=subprocess.PIPE
      ).communicate()
      output = output.split(b'\r\n')
      str_list = [
        x.decode('iso-8859-1', errors='ignore') for x in output
      ]
      for index, device_str in enumerate(str_list):
        if device_str.find('Instance ID:') != -1:
          # keep one set of Qualcomm driver in system to speed up
          # device installation
          device_description = str_list[index + 1]
          if (device_description.find('Qualcomm HS-USB WWAN') != -1
                  and qd_wan is False):
            qd_wan = True
            continue
          elif (device_description.find('Qualcomm HS-USB') != -1
                and qd_com is False):
            qd_com = True
            continue
          elif (device_description.find('Qualcomm USB Composite') != -1
                and qd_usb is False):
            qd_usb = True
            continue
          elif (device_description.find('QDSS Data') != -1
                and qd_data is False):
            qd_data = True
            continue
          elif (device_description.find('QDSS Control') != -1
                and qd_control is False):
            qd_control = True
            continue
          elif (device_description.find('ADB Interface') != -1
                and adb_interface is False):
            adb_interface = True
            continue

          device_id = (
            device_str.split(':')[1].strip().replace('&', '^&'))

          try:
            output2, err2 = subprocess.Popen(
              [batch, device_id, f'{async_index}-{index}'],
              stdout=subprocess.PIPE
            ).communicate()
            logger.info(output2.decode())

          except Exception as e:
            print(e)

    except Exception:
      pass
