"""Measurement function collections for Common testing."""
import json
import os
import re
import station_build_lib
import station_shared_lib.common
import subprocess
import time
from cte_test.common.dut.android import AndroidDut
from cte_test.common.equipment.rf.rns.cmw100.cmw100_base import Cmw100
from cte_test.common.equipment.rf.rns.cmp200.cmp200_base import Cmp200
from cte_test.common.lib.logging import log_dispatcher
from station_drivers.cmp180.cmp180_base import Cmp180
from mars.context import station
from station_build_lib import rf_builder
from utilities import decorators
from utilities import toolkits
from station_shared_lib.common import log_current_reading
from threading import Thread


class Common:
  """Common test functions."""

  def __init__(self):
    pass

  @decorators.test_plan_method_decorator
  def delay(self, test_data, method_params):
    """
    Test function to perform a real-time delay.
    """
    delay_time_ms = float(method_params['delay_ms'])
    time.sleep(delay_time_ms / 1000.0)

    if test_data is not None:
      test_logger = toolkits.get_test_loggers(test_data)
      test_logger.info('Running delay: %sms', delay_time_ms)

    return {'status': 0}

  @decorators.test_plan_method_decorator
  def station_info(self, test_data, method_params):
    """Retrieves station information.

    Args:
      test_data: Test data which describes testing
      method_params: A dictionary containing measurement parameters
    """
    # pylint: disable=unused-argument
    # pylint: disable=unused-variable
    test_logger = toolkits.get_test_loggers(test_data)

    result_dict = {}

    result_dict['test_config_yaml'] = os.path.basename(
      station.config.config_path)

    result_dict['station_loss_file'] = test_data.state['station_loss'][
      'station_loss_file']

    result_dict['station_loss_offset_file'] = \
      station_build_lib.config_yaml_dict.get(
        'station_loss_offset_file', 'Not found')

    station_loss_file_path = os.path.join(
      station_build_lib.config_yaml_dict['loss_root'],
      test_data.state['station_loss']['station_loss_file']
    )

    with open(station_loss_file_path, 'r', encoding='utf-8') as f:
      calibration_info = \
        f.readline().rstrip().strip(',').strip('"').replace('""', '"').replace(
          '","', ',')

    measurement_list = ['latest_calibration_dut', 'latest_calibration_time',
                        'latest_calibration_result']
    if 'calibration_' in calibration_info:
      calibration_info_dict = json.loads(calibration_info)
      for measurement in measurement_list:
        result_dict[measurement] = calibration_info_dict[measurement]
    else:
      for measurement in measurement_list:
        result_dict[measurement] = 'Not found'

    return result_dict

  @decorators.test_plan_method_decorator
  def dut_info(self, test_data, method_params):
    """Retrieves dut information.

    Args:
      test_data: Test data which describes testing
      method_params: A dictionary containing measurement parameters
    """
    test_logger = toolkits.get_test_loggers(test_data)

    dut = test_data.state['dut']
    slot = test_data.async_dut_index.strip()
    if hasattr(dut, 'dut_info'):
      if dut.dut_info.get('dut_memory_id') == id(dut):
        test_logger.info('Skip, because dut already has dut_info: %s',
                         dut.dut_info)

        return dut.dut_info

    measurement_list = method_params['measurements'].split(',')
    result_dict = {}

    result_dict['dut_memory_id'] = id(dut)

    if station_build_lib.config_yaml_dict.get('virtual_mode') is True:
      for measurement in measurement_list:
        if measurement == 'sku':
          result_dict['sku'] = f'virtual_sku_{str(slot[-1])}'
        elif measurement == 'battery_level':
          result_dict['battery_level'] = 60
        else:
          result_dict[measurement] = 'unknown'

      result_dict['device_config'] = f'virtual_device_config_{str(slot[-1])}'
      dut.dut_info = result_dict

      return result_dict

    result_dict['device_config'] = test_data.dut_info.device_config

    if isinstance(dut, AndroidDut):
      try:
        versions_dict = dut.versions()
        versions_dict = {k.replace(' ', '_'): v for k, v in
                         versions_dict.items()}
      # pylint: disable=bare-except
      except:
        versions_dict = {}
      for measurement in measurement_list:
        if measurement in versions_dict:
          result_dict[measurement] = str(versions_dict[measurement])
        elif measurement == 'sku':
          cmd = 'adb shell getprop ro.boot.cdt_hwid'
          response = dut.shell(cmd).stdout
          if '0x' in response:
            sku_id = int(response.replace('0x', '')[16:18], 16)
            result_dict['sku'] = \
              station_build_lib.config_yaml_dict['cdt_sku_id_map'][sku_id]
        elif measurement == 'battery_level':
          battery_level = dut.battery.get_level()
          result_dict['battery_level'] = float(battery_level)
        else:
          result_dict[measurement] = 'unknown'

      device_property_dict = {}
      if 'sku' in result_dict:
        device_property_dict['sku'] = result_dict['sku']
      if device_property_dict:
        test_data.SetMetadata(device_property=device_property_dict)

      test_data.SetMetadata(sw_ver=result_dict.get('software_version', ''))
      dut.dut_info = result_dict

      return result_dict

    else:
      raise NotImplementedError(
        f'dut_info function is not supported for {type(dut)} yet.'
      )

  @decorators.test_plan_method_decorator
  def equip_info(self, test_data, method_params):
    """Retrieves equip information.

    Args:
      test_data: Test data which describes testing
      method_params: A dictionary containing measurement parameters
    """
    # pylint: disable=unused-variable
    test_logger = toolkits.get_test_loggers(test_data)

    if station_build_lib.config_yaml_dict.get('virtual_mode') is True:
      result_dict = {}
      for measurement in method_params['measurements'].split(','):
        result_dict[measurement] = 'unknown'

      return result_dict

    result_dict = {}
    rf_equip = test_data.state['rf_equip']

    if isinstance(rf_equip, Cmw100):
      rf_equip_instrument_info = rf_equip.get_instrument_info()
      rf_equip_info_dict = {'rf_equip_' + key: value for key, value in
                            rf_equip_instrument_info.items()}
      for measurement in method_params['measurements'].split(','):
        if measurement in rf_equip_info_dict:
          if measurement == 'rf_equip_temperature_degC':
            result_dict[measurement] = float(rf_equip_info_dict[measurement])
          elif measurement == 'rf_equip_software_version':
            result_dict[measurement] = \
              rf_equip_info_dict[measurement].split(',')[0]
          else:
            result_dict[measurement] = str(rf_equip_info_dict[measurement])
        else:
          result_dict[measurement] = 'unknown'

      return result_dict

    if isinstance(rf_equip, Cmp200):
      equip_info = rf_equip.get_instrument_info()
      equip_id = rf_equip.get_instrument_id().strip('"')
      equip_sw_options = rf_equip.get_instrument_software_options().strip('"')
      equip_hw_options = rf_equip.get_instrument_hardware_options().strip('"')
      equip_temperature = float(rf_equip.get_temperature().strip())
      equip_rf_port = rf_equip.get_rf_port().strip()
      for measurement in method_params['measurements'].split(','):
        if measurement == 'rf_equip_manufacturer':
          result_dict[measurement] = equip_info.split(',')[0]
        elif measurement == 'rf_equip_model':
          result_dict[measurement] = equip_info.split(',')[1]
        elif measurement == 'rf_equip_software_version':
          result_dict[measurement] = equip_info.split(',')[3]
        elif measurement == 'rf_equip_serial_number':
          result_dict[measurement] = equip_id
        elif measurement == 'rf_equip_software_options':
          result_dict[measurement] = equip_sw_options
        elif measurement == 'rf_equip_hardware_options':
          result_dict[measurement] = equip_hw_options
        elif measurement == 'rf_equip_temperature_degC':
          result_dict[measurement] = equip_temperature
        elif measurement == 'rf_equip_rf_port':
          result_dict[measurement] = equip_rf_port
        else:
          result_dict[measurement] = 'unknown'
      return result_dict

    if isinstance(rf_equip, Cmp180):
      rf_equip_instrument_info = rf_equip.get_instrument_info()
      rf_equip_info_dict = {'rf_equip_' + key: value for key, value in
                            rf_equip_instrument_info.items()}
      for measurement in method_params['measurements'].split(','):
        if measurement in rf_equip_info_dict:
          if measurement == 'rf_equip_temperature_degC':
            result_dict[measurement] = float(rf_equip_info_dict[measurement])
          elif measurement == 'rf_equip_software_version':
            result_dict[measurement] = \
              rf_equip_info_dict[measurement].split(',')[0]
          else:
            result_dict[measurement] = str(rf_equip_info_dict[measurement])
        else:
          result_dict[measurement] = 'unknown'

      return result_dict

    else:
      raise NotImplementedError(
        f'equip_info function is not supported for {type(rf_equip)} yet.'
      )

  @decorators.test_plan_method_decorator
  def set_station_bits(self, test_data, method_params):
    """Sets the station bits on the Android device under test (DUT).

    This function sets the station bits on the DUT using the provided
    test data and station information. It then retrieves the station bits
    and logs the results.

    Args:
      test_data: Test data which describes testing
      method_params: A dictionary containing measurement parameters.
    """
    # pylint: disable=unused-argument
    test_logger = toolkits.get_test_loggers(test_data)

    dut = test_data.state['dut']
    if isinstance(dut, AndroidDut):
      dut.set_station_bits(
        station_id=station.identity.station_id,
        test_status=test_data.GetCurrentTestResult(),
        test_mode=station.config.station_mode
      )

      station_bits_results = dut.get_station_bits()
      if len(station_bits_results) > 0:
        log_entries = []
        for result in station_bits_results:
          formatted_time = toolkits.convert_unix_timestamp_to_strftime(
            result['timestamp']
          )
          log_entry = (
            f'time: {formatted_time}, '
            f"station_id: {result['station_id']}, "
            f"test_mode: {result['test_mode']}, "
            f"test_status: {result['test_status']}"
          )
          log_entries.append(log_entry)

        test_logger.info('Station bits results:\n%s', '\n'.join(log_entries))
        # checking read stations_bits info
        if all(
            [station_bits_results[0][
               'station_id'] == station.identity.station_id,
             station_bits_results[0][
               'test_status'] == test_data.GetCurrentTestResult(),
             station_bits_results[0][
               'test_mode'] == station.config.station_mode
             ]
        ):
          return {'status': 0}
        else:
          raise ValueError('The latest station_bits information does not match '
                           'the one set in this run')
      else:
        raise ValueError('No station bits results retrieved.')

    else:
      raise NotImplementedError(
        f'set_station_bits function is not supported for {type(dut)} yet.'
      )

  @decorators.test_plan_method_decorator
  def get_bugreport(self, test_data, method_params):
    """Retrieves a bug report from the Android device under test (DUT).

    This function triggers the generation of a bug report on the DUT and
    saves it to a file.

    Args:
      test_data: Test data which describes testing
      method_params: A dictionary containing measurement parameters.
    """
    # pylint: disable=unused-argument
    dut = test_data.state['dut']
    if isinstance(dut, AndroidDut):
      station_name = station.identity.station_name
      bugreport_folder = os.path.join(log_dispatcher.DEFAULT_ROOT_FOLDER,
                                      station_name,
                                      f'slot_{test_data.async_dut_index}',
                                      'bugreport')
      os.makedirs(bugreport_folder, exist_ok=True)
      response = dut.bugreport(file_path=bugreport_folder, timeout=300)
      re_search_result = re.search(pattern='bugreports/bugreport-.*.zip',
                                   string=response.stdout)
      if re_search_result:
        sn = test_data.dut_sn
        default_bugreport_file_name = re_search_result.group().replace(
          'bugreports/', '')
        default_bugreport_file_path = os.path.join(bugreport_folder,
                                     default_bugreport_file_name)
        bugreport_file_path = os.path.join(bugreport_folder,
                              f'{sn}_{default_bugreport_file_name}')
        os.rename(default_bugreport_file_path, bugreport_file_path)

      return {'status': 0}
    else:
      raise NotImplementedError(
        f'get_bugreport function is not supported for {type(dut)} yet.'
      )

  @decorators.test_plan_method_decorator
  def run_cmd_file(self, test_data, method_params):
    """Executes a cmd file of commands on the device under test (DUT).

    Args:
      test_data: Test data which describes testing
      method_params: A dictionary containing measurement parameters.
        - 'params': A string representation of a dictionary containing:
          - 'file_path': The path to the cmd_file.
          - 'run_mode': The mode to run the cmd_file in ('iteration' or
                        'subprocess').
          - 'except_on_error': Whether to raise an exception on error.
    """
    test_logger = toolkits.get_test_loggers(test_data)

    # pylint: disable=broad-except
    dut = test_data.state['dut']
    if isinstance(dut, AndroidDut):
      params_dict = toolkits.str_to_dict(method_params['params'])
      file_path = os.path.abspath(params_dict['file_path'])
      run_mode = params_dict.get('run_mode', 'iteration').lower()
      except_on_error = params_dict.get('except_on_error', True)
      if isinstance(except_on_error, str):
        except_on_error = except_on_error.lower() == 'true'
      if not os.path.exists(file_path):
        raise FileNotFoundError(f"File '{file_path}' not found.")

      test_logger.info("Running cmd_file: '%s' in %s mode...",
                       file_path, run_mode)

      if run_mode.lower() == 'iteration':
        with open(file_path, mode='r', encoding='utf-8') as cmd_file:
          cmd_line_list = cmd_file.readlines()
        for cmd_line in cmd_line_list:
          cmd_line = cmd_line.rstrip()
          if not cmd_line.startswith('#'):
            test_logger.info("Write command: '%s'", cmd_line)
            if cmd_line.lower().startswith('adb'):
              response = dut.cmd(command=cmd_line,
                                 except_on_error=except_on_error)
              test_logger.info("stdout: '%s'\nstderr: '%s'",
                               response.stdout, response.stderr)

      elif run_mode.lower() == 'subprocess':
        with subprocess.Popen(file_path, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, encoding='utf-8') as p:
          stdout, stderr = p.communicate()
          test_logger.info("stdout: '%s'\nstderr: '%s'", stdout, stderr)
          if (
              ('fail' in stderr.lower()) or (
              'error' in stderr.lower()) or (
                  'permission denied' in stderr.lower())
          ) and except_on_error:
            raise ValueError(
              f"run cmd_file: '{file_path}', but got error: '{stderr}'")

      else:
        raise NotImplementedError(
          f'run_mode {run_mode} is not supported yet.')

      return {'status': 0}
    else:
      raise NotImplementedError(
        f'run_cmd_file function is not supported for {type(dut)} yet.')

  @decorators.test_plan_method_decorator
  def write_updated_loss(self, test_data, method_params):
    """
    update loss and write calibration information into loss file

    Args:
      test_data: Test data which describes testing
      method_params: A dictionary containing measurement parameters
    """
    # pylint: disable=unused-argument
    test_logger = toolkits.get_test_loggers(test_data)

    if station.config.station_mode.lower() != 'calibration':
      test_logger.info(
        'Skip, because the write_updated_loss function only runs in '
        'calibration mode')
      return {'status': 0}

    # pylint: disable=broad-except
    try:
      calibration_info_dict = {}
      calibration_info_dict['latest_calibration_dut'] = test_data.dut_sn
      calibration_info_dict[
        'latest_calibration_time'] = toolkits.convert_ms_to_strftime(
        test_data.start_time)
      calibration_info_dict[
        'latest_calibration_result'] = test_data.GetTestFinalResult()
      calibration_info = json.dumps(calibration_info_dict)

      file_name = test_data.state['config_yaml_dict']['station_loss_file']
      rf_builder.rf_loss_manager.write_updated_loss(
        file_name=file_name,
        first_line_info=calibration_info
      )
      test_logger.info('Write updated loss to: %s', file_name)

      file_name = test_data.state['config_yaml_dict']['estimated_loss_file']
      rf_builder.rf_loss_manager.write_updated_loss(
        file_name=file_name
      )
      test_logger.info('Write updated loss to: %s', file_name)

      return {'status': 0}

    except Exception as error:
      toolkits.show_pop_window(
        test_data=test_data,
        title='Error',
        message=str(error),
        message_style={
          'font_size': '24px', 'font_weight': 'bold', 'font_color': 'red'},
        left_btn_msg=None, right_btn_msg='OK',
        win_type='web-dialog',
        timeout_s=60,
      )

      raise ValueError(f'Error write updated_loss: {error}') from error

    finally:
      rf_builder.rf_loss_manager.initiate()

  @decorators.test_plan_method_decorator
  def power_on(self, test_data, method_params):
    test_logger = toolkits.get_test_loggers(test_data)
    try:
      test_data.state['rf_psu'].voltage = float(method_params.get('voltage', 4))
      test_data.state['rf_psu'].current = float(method_params.get('current', 5))
      test_data.state['rf_psu'].turn_on()
      delay = float(method_params.get('delay_ms', 0)) / 1000
      time.sleep(delay)
      test_logger.info(f'power_on,delay: {delay}s')
      return {'status': 0}
    except Exception as e:  # pylint: disable=broad-except
      test_logger.error(f'power_on error: {e}')
      return {'status': 1}

  @decorators.test_plan_method_decorator
  def change_voltage(self, test_data, method_params):
    test_logger = toolkits.get_test_loggers(test_data)
    try:
      test_data.state['rf_psu'].voltage = float(method_params.get('voltage', 4))
      delay = float(method_params.get('delay_ms', 0)) / 1000
      time.sleep(delay)
      test_logger.info(f'Change voltage,delay: {delay}s')
      return {'status': 0}
    except Exception as e:  # pylint: disable=broad-except
      test_logger.error(f'Change voltage error: {e}')
      return {'status': 1}

  @decorators.test_plan_method_decorator
  def change_current(self, test_data, method_params):
    test_logger = toolkits.get_test_loggers(test_data)
    try:
      test_data.state['rf_psu'].current = float(method_params.get('current', 5))
      delay = float(method_params.get('delay_ms', 0)) / 1000
      time.sleep(delay)
      test_logger.info(f'change current,delay: {delay}s')
      return {'status': 0}
    except Exception as e:  # pylint: disable=broad-except
      test_logger.error(f'change current error: {e}')
      return {'status': 1}

  @decorators.test_plan_method_decorator
  def power_off(self, test_data, method_params):
    # pylint: disable=unused-argument
    test_logger = toolkits.get_test_loggers(test_data)
    try:
      test_data.state['rf_psu'].turn_off()
      test_logger.info('power_off')
      return {'status': 0}
    except Exception as e:  # pylint: disable=broad-except
      test_logger.error(f'power_off error: {e}')
      return {'status': 1}

  @decorators.test_plan_method_decorator
  def fixture_battery_on(self, test_data, method_params):
    # pylint: disable=unused-argument
    test_logger = toolkits.get_test_loggers(test_data)
    try:
      test_data.state['rf_fixture'].battery_on(index=test_data.dut_index)
      test_logger.info('fixture_battery_on')
      return {'status': 0}
    except Exception as e:  # pylint: disable=broad-except
      test_logger.error(f'fixture_battery_on error: {e}')
      return {'status': 1}

  @decorators.test_plan_method_decorator
  def fixture_battery_off(self, test_data, method_params):
    # pylint: disable=unused-argument
    test_logger = toolkits.get_test_loggers(test_data)
    try:
      test_data.state['rf_fixture'].battery_off(index=test_data.dut_index)
      test_logger.info('fixture_battery_off')
      return {'status': 0}
    except Exception as e:  # pylint: disable=broad-except
      test_logger.error(f'fixture_battery_off error: {e}')
      return {'status': 1}

  @decorators.test_plan_method_decorator
  def fixture_usb_on(self, test_data, method_params):
    # pylint: disable=unused-argument
    test_logger = toolkits.get_test_loggers(test_data)
    try:
      test_data.state['rf_fixture'].usb_on(index=test_data.dut_index)
      test_logger.info('fixture_usb_on')
      return {'status': 0}
    except Exception as e:  # pylint: disable=broad-except
      test_logger.error(f'fixture_usb_on_error_solt:{e}')
      return {'status': 1}

  @decorators.test_plan_method_decorator
  def fixture_usb_off(self, test_data, method_params):
    # pylint: disable=unused-argument
    test_logger = toolkits.get_test_loggers(test_data)
    try:
      test_data.state['rf_fixture'].usb_off(index=test_data.dut_index)
      test_logger.info('fixture_usb_off')
      return {'status': 0}
    except Exception as e:  # pylint: disable=broad-except
      test_logger.error(f'fixture_usb_off error: {e}')
      return {'status': 1}

  @decorators.test_plan_method_decorator
  def shieldingbox_close(self, test_data, method_params):
    # pylint: disable=unused-argument
    test_logger = toolkits.get_test_loggers(test_data)
    try:
      test_data.state['rf_shield_box'].close_door()
      time.sleep(0.5)

      start_time = time.time()
      timeout = 10
      check_close_door = ''

      while (
          'CLOSE' not in check_close_door
          and (time.time() - start_time) < timeout
      ):
        (_, message) = test_data.state['rf_shield_box'].door_status()
        check_close_door = str(message.stdout)
        test_logger.info(f'Current shield box door status: {check_close_door}')
        if 'CLOSE' not in check_close_door:
          time.sleep(0.1)

      if 'CLOSE' not in check_close_door:
        raise ValueError(
          f'close Shield box timeout {timeout} s. '
          f'Current status: {check_close_door}'
        )
      return {'status': 0}
    except Exception as e:  # pylint: disable=broad-except
      test_logger.error(f'shieldingbox_close error: {e}')
      return {'status': 1}

  @decorators.test_plan_method_decorator
  def shieldingbox_open(self, test_data, method_params):
    # pylint: disable=unused-argument
    test_logger = toolkits.get_test_loggers(test_data)
    try:
      test_data.state['rf_shield_box'].open_door()
      time.sleep(0.5)

      start_time = time.time()
      timeout = 10
      check_open_door = ''

      while (
          'OPEN' not in check_open_door and (time.time() - start_time) < timeout
      ):
        (_, message) = test_data.state['rf_shield_box'].door_status()
        check_open_door = str(message.stdout)
        test_logger.info(f'Current shield box door status: {check_open_door}')
        if 'OPEN' not in check_open_door:
          time.sleep(0.1)
      if 'OPEN' not in check_open_door:
        raise ValueError(
          f'open Shield box timeout {timeout} s.'
          f'Current status: {check_open_door}'
        )
      return {'status': 0}
    except Exception as e:  # pylint: disable=broad-except
      test_logger.error(f'shieldingbox_open error: {e}')
      return {'status': 1}

  @decorators.test_plan_method_decorator
  def leakage_current(self, test_data, method_params):
    # pylint: disable=unused-argument
    if 'pretest_current' in test_data.state:
      pretest_current = test_data.state['pretest_current']
      return {'leakage_current': float(pretest_current)}
    else:
      pretest_current = log_current_reading(test_data)
      return {'leakage_current': float(pretest_current)}

  @decorators.test_plan_method_decorator
  # pylint: disable=unused-argument
  def pretest(self, test_data, method_params):
    # pylint: disable=unused-argument
    test_logger = toolkits.get_test_loggers(test_data)
    try:
      test_data.state['rf_fixture'].usb_off(index=test_data.dut_index)
      test_data.state['rf_fixture'].battery_off(index=test_data.dut_index)
      test_data.state['rf_psu'].turn_off()
      test_data.state['rf_shield_box'].close_door()
      time.sleep(0.5)

      start_time = time.time()
      timeout = 10
      check_close_door = ''

      while (
          'CLOSE' not in check_close_door
          and (time.time() - start_time) < timeout
      ):
        (_, message) = test_data.state['rf_shield_box'].door_status()
        check_close_door = str(message.stdout)
        test_logger.info(f'Current shield box door status: {check_close_door}')
        if 'CLOSE' not in check_close_door:
          time.sleep(0.1)

      if 'CLOSE' not in check_close_door:
        raise ValueError(
          f'close Shield box timeout {timeout} s. '
          f'Current status: {check_close_door}'
        )

      # Turn on power
      test_data.state['rf_psu'].voltage = 4
      test_data.state['rf_psu'].current = 5
      test_data.state['rf_fixture'].battery_on(index=test_data.dut_index)
      time.sleep(0.5)
      pretest_current = log_current_reading(test_data)
      test_data.state['pretest_current'] = pretest_current
      test_data.state['rf_psu'].turn_on()
      test_data.state['rf_fixture'].usb_on(index=test_data.dut_index)
      return {'status': 0}

    except ValueError as e:
      test_logger.error(f'pretest test plan error: {e}')
    except Exception as e:  # pylint: disable=broad-except
      test_logger.error(f'An unexpected error occurred during pretest: {e}')
      return {'status': 1}

  @decorators.test_plan_method_decorator
  # pylint: disable=unused-argument
  def posttest(self, test_data, method_params):
    # pylint: disable=unused-argument
    test_logger = toolkits.get_test_loggers(test_data)
    try:
      test_data.state['rf_fixture'].usb_off(index=test_data.dut_index)
      test_data.state['rf_fixture'].battery_off(index=test_data.dut_index)
      test_data.state['rf_psu'].turn_off()
      test_data.state['rf_shield_box'].open_door()
      time.sleep(0.5)

      start_time = time.time()
      timeout = 10
      check_open_door = ''
      while (
          'OPEN' not in check_open_door and (time.time() - start_time) < timeout
      ):
        (_, message) = test_data.state['rf_shield_box'].door_status()
        check_open_door = str(message.stdout)
        test_logger.info(f'Current shield box door status: {check_open_door}')
        if 'OPEN' not in check_open_door:
          time.sleep(0.1)
      if 'OPEN' not in check_open_door:
        raise ValueError(
          f'open Shield box timeout {timeout} s.'
          f'Current status: {check_open_door}'
        )
      return {'status': 0}
    except ValueError as e:
      test_logger.error(f'posttest test plan error: {e}')
    except Exception as e:  # pylint: disable=broad-except
      test_logger.error(f'An unexpected error occurred during posttest: {e}')
      return {'status': 1}

  @decorators.test_plan_method_decorator
  # pylint: disable=unused-argument
  def current_check(self, test_data, method_params):
    test_logger = toolkits.get_test_loggers(test_data)
    if test_data.state.get('dut') is not None:
      test_data.state['dut'].teardown()
      # Power-off Protection
      dut = test_data.state['dut']
      # if test_data.GetTestFinalResult() == 'FAIL':
      #  dut.bugreport()
      dut.shell('adb shell svc wifi disable')
      dut.shell('adb shell svc bluetooth disable')
      dut.shell('adb shell sync')
      dut.shell('adb shell setprop sys.powerctl shutdown')
      test_data.state['dut'] = None

    require_current = float(
      method_params.get('current_limit', 0.027))  # Current limit A
    timeout = float(method_params.get('timeout', 20))
    check_interval = 1

    test_logger.info(
      f'\n--- wait for current lower than {require_current}A turn off PS ---'
    )
    start_time = time.time()
    try:
      test_data.state['rf_fixture'].usb_off(index=test_data.dut_index)
      current_reading = float(test_data.state['rf_psu'].current)

      while (
          current_reading >= require_current
          and (time.time() - start_time) < timeout
      ):
        current_reading = float(test_data.state['rf_psu'].current)
        test_logger.info(
          f'current: {current_reading:.4f}A (goal < {require_current}A)'
        )
        if current_reading >= require_current:
          time.sleep(check_interval)
        else:
          break

      if current_reading < require_current:
        final_current = current_reading
        test_logger.info('current check pass ')
        test_data.state['rf_psu'].turn_off()
        test_logger.info('power off')
        return {'current_check': float(final_current)}
      else:
        test_logger.warning('current check fail')
        test_data.state['rf_psu'].turn_off()
        final_current = current_reading
        test_logger.info('power off for current check fail')
        return {'current_check': float(final_current)}

    except ValueError as e:
      test_logger.error(f'Current check error: {e}')
      return {'status': 1}

  @decorators.test_plan_method_decorator
  def wait_for_device(self, test_data, method_params):
    test_logger = toolkits.get_test_loggers(test_data)
    if test_data.state.get('dut') is None:
      if test_data.state.get('adb_manager') is not None:
        timeout = float(method_params.get('phase_timeout', 30))
        dut = station_build_lib.driver_manager.build_dut_driver(
          test_data,
          timeout=timeout
        )
        if not dut:
          raise IOError('Android dut is not able to be created')
        test_data.state['dut'] = dut
        try:
          dut.adb.cmd('adb root')
          dut.set_current_time()
          test_logger.info(
            'Success to set time on the device to the current time')
        # pylint: disable=bare-except
        except:
          test_logger.info(
            'Failed to set time on the device to the current time')
      else:
        raise NotImplementedError('non-android dut is not supported.')

    return {'status': 0}

  @decorators.test_plan_method_decorator
  def equip_check(self, test_data, method_params):
    """Check that required equipment software are installed in equipment.
       Check to make sure equipment temperature is within operating range.

    Args:
      test_data: Test data which describes testing
      method_params: A dictionary containing measurement parameters
    """
    test_logger = toolkits.get_test_loggers(test_data)

    # --- Internal helper to parse the version string ---
    # def parse_version_string(v_string):
    #   if not v_string or not isinstance(v_string, str):
    #     raise ValueError(
    #       'software_version format is not correct')
    #
    #   version_dict = {}
    #   parts = v_string.split(',')
    #
    #   if parts:
    #     version_dict['CMP180_BASE'] = parts[0]
    #
    #   for part in parts[1:]:
    #     if '=' in part:
    #       key, value = part.split('=', 1)
    #       version_dict[key.strip()] = value.strip()
    #   return version_dict

    if station_build_lib.config_yaml_dict.get('virtual_mode') is True:
      return {'status': 0}

    # pylint: disable=broad-except
    try:
      rf_equip = test_data.state['rf_equip']
      if isinstance(rf_equip, Cmp180):
        rf_equip_instrument_info = rf_equip.get_instrument_info()
        # equip_software_version = rf_equip_instrument_info['software_version']
        # required_software_version = method_params.get('software_version' ,
        # None)
        equip_temperature_degc = rf_equip_instrument_info['temperature_degC']
        required_temperature_degc = method_params.get('temperature_degC', None)
        test_logger.info(
          # f'\n   equip_software_version: '
          # f'{equip_software_version}'
          # f'\nrequired_software_version: '
          # f'{required_software_version}'
          f'\nequip_temperature_degC: {equip_temperature_degc}'
          f'\nrequired_temperature_degC: '
          f'{required_temperature_degc}'
        )
        # Check for missing or mismatched software_version
        # if not required_software_version:
        #   raise KeyError(
        #     '- ERROR: "software_version" key is missing in test plan.')
        # else:
        #   required_versions = parse_version_string(required_software_version)
        #   current_versions = parse_version_string(equip_software_version)
        #
        #   for software, version in required_versions.items():
        #     if software not in current_versions:
        #       raise ValueError(f'- ERROR: software "{software}" is missing.')
        #     elif version != current_versions.get(software):
        #       raise ValueError(f'- ERROR: software "{software}" '
        #                        f'version mismatch. Required: '
        #                        f'"{version}", Current: '
        #                        f'"{current_versions.get(software)}".')

        # Check to make sure equipment temperature is within operating range
        if not required_temperature_degc:
          raise KeyError('- ERROR: "temperature_degC" key is '
                         'missing in test plan.')
        else:
          try:
            required_temp = float(required_temperature_degc)
            current_temp = float(equip_temperature_degc)
            if current_temp > required_temp:
              raise ValueError(f'- ERROR: Temperature too high. '
                               f'Current: {current_temp}°C, exceeds '
                               f'required max: {required_temp}°C.')
          except Exception as e:
            raise e
        return {'status': 0}

      else:
        raise NotImplementedError(f'equip_check function is not supported for'
                                  f' {type(rf_equip)} yet.')
    except Exception as e:  # pylint: disable=broad-except
      test_logger.error(f'An unexpected error occurred during equip_check: {e}')
      error_message = f'{e}'
      toolkits.show_pop_window(
        test_data=test_data,
        title='equip_check Error',
        message=error_message,
        message_style={
          'font_size': '24px', 'font_weight': 'bold', 'font_color': 'red'},
        left_btn_msg=None, right_btn_msg='OK',
        win_type='web-dialog',
        timeout_s=60,
      )

  @decorators.test_plan_method_decorator
  def airplane_mode_enable(self, test_data, method_params):
    """enable airplane_mode"""
    # pylint: disable=unused-argument
    # pylint: disable=unused-variable
    test_logger = toolkits.get_test_loggers(test_data)

    dut = test_data.state['dut']
    if isinstance(dut, AndroidDut):
      dut.shell('adb shell cmd connectivity airplane-mode enable')
      response = dut.shell(
        'adb shell cmd connectivity airplane-mode').stdout.strip()
      if response == 'enabled':
        return {'status': 0}
      else:
        return {'status': 1}
    else:
      raise NotImplementedError(
        f'airplane_mode_enable function is not supported for {type(dut)} yet.'
      )

  @decorators.test_plan_method_decorator
  def airplane_mode_disable(self, test_data, method_params):
    """disable airplane_mode"""
    # pylint: disable=unused-argument
    # pylint: disable=unused-variable
    test_logger = toolkits.get_test_loggers(test_data)

    dut = test_data.state['dut']
    if isinstance(dut, AndroidDut):
      dut.shell('adb shell cmd connectivity airplane-mode disable')
      response = dut.shell(
        'adb shell cmd connectivity airplane-mode').stdout.strip()
      if response == 'disabled':
        return {'status': 0}
      else:
        return {'status': 1}
    else:
      raise NotImplementedError(
        f'airplane_mode_disable function is not supported for {type(dut)} yet.'
      )

  @decorators.test_plan_method_decorator
  # pylint: disable=unused-argument
  def disable_usb_charging(self, test_data, method_params):
    """Disable USB charging.

    Args:
      test_data: Test data which describes testing
      method_params: A dictionary containing measurement parameters
    """
    try:
      dut = test_data.state['dut']
      cmd = 'adb shell charging off'
      dut.shell(cmd)
      return {'status': 0}
    except Exception as err:
      raise ValueError(f'{err}') from err

  @decorators.test_plan_method_decorator
  def android_dut_teardown(self, test_data, method_params):
    """teardown the Android device"""
    # pylint: disable=unused-argument
    test_logger = toolkits.get_test_loggers(test_data)
    try:
      dut = test_data.state.get('dut')
      reboot_flag = method_params.get('reboot', False)
      if dut:
        dut.teardown(reboot_flag)
        del test_data.state['dut']
      return {'status': 0}
    # pylint: disable=broad-except
    except Exception as error:
      test_logger.error('Error: %s', error)
      return {'status': 1}

  @decorators.test_plan_method_decorator
  def restart_adb_server(self, test_data, method_params):
    """restart the adb server"""
    # pylint: disable=unused-argument
    if test_data:
      test_logger = toolkits.get_test_loggers(test_data)
    try:
      thread = Thread(
        target=station_shared_lib.common.restart_adb_server_async,
        args=(test_data,),
        daemon=True)
      thread.start()
      return {'status': 0}
    # pylint: disable=broad-except
    except Exception as error:
      if test_data:
        test_logger.error('Error: %s', error)
      return {'status': 1}
