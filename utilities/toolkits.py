"""toolkit library"""
from cte_test.common.equipment.base_rf import RfDirection
from cte_test.common.lib.logging import log_dispatcher
from datetime import datetime, timedelta
from decimal import Decimal
from mars.input import csv_limit
from mars.context import station
from mars.core.measurement import Measurement
from station_build_lib import rf_builder
from typing import OrderedDict, Union
import csv
import hashlib
import importlib
import json
import logging
import mars
import numpy as np
import os
import pandas as pd
import pytz
import shutil
import station_build_lib
import time

_test_logger_name = 'DF_test_logger'


def run_non_phase_plan(process, test_data=None, logger=None):
  """Runs non-phase test plan for a given process."""
  # pylint: disable = unused-variable

  test_logger = get_test_loggers(test_data) if test_data else logger

  test_plan_df = station_build_lib.non_phase_plan_df_dict[process]

  for _, row in test_plan_df.iterrows():
    class_name, function_name = row.method.split('.')
    module_folder = station_build_lib.used_planner_lib
    module = station_build_lib.module_path_cache.get(class_name)
    if module is None:
      for filename in os.listdir(module_folder):
        if filename.endswith('.py'):
          file_path = os.path.join(module_folder, filename)
          try:
            spec = importlib.util.spec_from_file_location(filename[:-3],
                                                          file_path)
            module = importlib.util.module_from_spec(spec)
            with open(file_path, 'r', encoding='utf-8') as f:
              content = f.read()
            if f'class {class_name}' in content:
              spec.loader.exec_module(module)
              if hasattr(module, class_name):
                station_build_lib.module_path_cache[class_name] = module
                break
          except (ImportError, AttributeError):
            pass

    module = station_build_lib.module_path_cache.get(class_name)
    if module is None:
      error = f'Could not find class {class_name} in {module_folder}'

      test_logger.error(error)

      raise ValueError(error)

    module_class = getattr(module, class_name)
    instance = module_class()
    function = getattr(instance, function_name)

    row_dict = row.to_dict()
    method_params = {key: value for key, value in row_dict.items() if
                     (value not in ('', float('nan'), None)) and
                     (not (isinstance(value, float) and np.isnan(value)))}

    test_logger.info('%s Starting run %s.%s %s',
                     '=' * 20, module_class.__module__, row.method, '=' * 20)

    start_time = time.time()

    result = function(test_data, method_params)

    running_time = time.time() - start_time

    test_logger.info('%s Finishing run %s.%s: %ds %s',
                     '=' * 20,
                     module_class.__module__, row.method, running_time,
                     '=' * 20)


def str_to_dict(input_str: str, delimiter: str = ',', separator: str = ':'
                ) -> dict:
  """Converts a string to a dictionary.

  The input string should be in the format "key1:value1,key2:value2,...",
  where the delimiter separates key-value pairs and the separator separates
  the key and value within each pair.

  Args:
    input_str: The input string to convert.
    delimiter: The delimiter separating key-value pairs (default: ",").
    separator: The separator separating key-value pairs (default: ":").
  """
  result_dict = {}
  try:
    pairs = input_str.split(delimiter)
    for pair in pairs:
      key, value = pair.split(separator)
      result_dict[key.strip()] = value.strip()
  except ValueError as e:
    raise ValueError(
      'Invalid input string format. Expected format: '
      f"'key1{separator}value1{delimiter}key2{separator}value2...'") from e
  return result_dict


def convert_unix_timestamp_to_strftime(timestamp: Union[int, float, str],
                                       timezone: str = 'Asia/Shanghai',
                                       time_format: str = '%Y-%m-%d %H:%M:%S'
                                       ) -> str:
  """Converts a Unix timestamp to local time.

  Args:
    timestamp: The Unix timestamp as an integer, float, or string.
    timezone: (e.g., 'Asia/Shanghai', 'UTC', 'America/Los_Angeles').
              Defaults to 'Asia/Shanghai'.
    time_format: The desired output format string (e.g., '%Y-%m-%d %H:%M:%S').
            Defaults to '%Y-%m-%d %H:%M:%S'.
  """
  try:
    timestamp = int(timestamp)
  except ValueError as e:
    raise ValueError(
      'timestamp must be an integer, float, or string representing an integer.'
    ) from e

  try:
    tz = pytz.timezone(timezone)
  except pytz.UnknownTimeZoneError as e:
    raise pytz.UnknownTimeZoneError(f'Unknown timezone: {timezone}') from e

  dt = datetime.fromtimestamp(timestamp, tz=tz)
  return dt.strftime(time_format)


def convert_ms_to_strftime(ms: Union[int, float, str],
                           timezone: str = 'Asia/Shanghai',
                           time_format: str = '%Y-%m-%d %H:%M:%S') -> str:
  """Converts milliseconds to local time.

  Args:
    ms: Milliseconds since epoch as an integer, float, or string.
    timezone: (e.g., 'Asia/Shanghai', 'UTC', 'America/Los_Angeles').
              Defaults to 'Asia/Shanghai'.
    time_format: The desired output format string (e.g., '%Y-%m-%d %H:%M:%S').
            Defaults to '%Y-%m-%d %H:%M:%S'.
  """
  try:
    ms = float(ms)
  except ValueError as e:
    raise ValueError(
      'ms value must be an integer, float, or string representing a number.'
    ) from e

  try:
    tz = pytz.timezone(timezone)
  except pytz.UnknownTimeZoneError as e:
    raise pytz.UnknownTimeZoneError(f'Unknown timezone: {timezone}') from e

  dt = datetime.fromtimestamp(ms / 1000, tz=tz)
  return dt.strftime(time_format)


def is_numberizable(value):
  """
  Checks if a value can be converted to a number (int or float).

  Args:
      value: The value to check.

  Returns:
      True if the value can be converted to a number, False otherwise.
  """
  try:
    float(value)  # Try converting to a float, as it encompasses integers
    return True
  except ValueError:
    return False


def instrument_assign_path_loss(test_data,
                                technology: str,
                                path_direction: RfDirection,
                                quired_rf_connector_map_table: pd.DataFrame):
  """
  Assigns path loss to instruments based on technology and connector mapping.

  Args:
    test_data: Test data which describes the test and contains cached objects.
    technology: Technology string.
    quired_rf_connector_map_table: quired_rf_connector_map_table
  """
  test_logger = get_test_loggers(test_data)
  rf_equip = test_data.state.get('rf_equip')
  if rf_equip is None:
    raise ValueError('Can not get rf_equip driver from test_data.state')

  try:
    technoloy_loss_table = test_data.state[
      'station_loss']['technology_loss_table'][technology]
  except KeyError as e:
    raise ValueError(f'Missing {technology} technology_loss_table: {e}') from e

  quired_rf_connector_map_table['path_direction'] = path_direction.name
  assigned_path_loss_table = pd.merge(quired_rf_connector_map_table,
                                      technoloy_loss_table,
                                      how='left')

  na_df = assigned_path_loss_table[assigned_path_loss_table[
    'center_freq'].isna()]
  if na_df.empty is False:
    na_info_list = na_df[
      na_df.columns[:na_df.columns.get_loc('path_direction') + 1]].to_dict(
      'records')
    raise ValueError(f'Can not find loss for {na_info_list}')

  for instrument_connector in assigned_path_loss_table[
    'instrument_connector'].unique():
    filtertration = assigned_path_loss_table[
                      'instrument_connector'] == instrument_connector

    freq_loss_table = assigned_path_loss_table[filtertration][
      ['center_freq', 'loss_value']
    ].drop_duplicates(subset=['center_freq'], keep='last')

    if technology == 'NR5G_MMW':
      freq_loss_table['center_freq'] = freq_loss_table['center_freq'] * 1e6
      antenna_connector = (
        assigned_path_loss_table['antenna_connector'].unique()[0]
      )
      table_name = (
        f'{path_direction.name}_{antenna_connector}_sub_inst'
        f'{rf_equip.get_instrument_sub_index()}'
      )
    else:
      table_name = f'{path_direction.name}_{instrument_connector}_sub_inst' \
                   f'{rf_equip.device_sub_index}'

    read_freq_loss_dict = freq_loss_table.set_index('center_freq')[
      'loss_value'].to_dict()

    existing_freq_loss_dict = test_data.state['station_loss'][
      'equip_loss_table'].get(table_name)

    if existing_freq_loss_dict != read_freq_loss_dict:
      if technology == 'NR5G_MMW':
        rf_equip.assign_path_loss(
          direction=path_direction,
          rf_port=rf_equip.get_rf_port(),
          path_name=table_name,
          path_loss_table=read_freq_loss_dict,
        )
      else:
        rf_equip.assign_path_loss(
          direction=path_direction,
          rf_port=instrument_connector,
          path_loss_table=read_freq_loss_dict,
        )

      test_data.state['station_loss']['equip_loss_table'][
        table_name] = read_freq_loss_dict

      test_logger.info('Assigning %s path_loss_table: %s',
                       table_name, read_freq_loss_dict)
    else:
      test_logger.info(
        'Using existing %s path_loss_table: %s',
        table_name, read_freq_loss_dict
      )

  return assigned_path_loss_table


def get_technology_loss_table(test_data,
                              technology,
                              add_loss_to_measurement=False):
  """
  Get technology_loss_table and save it in test_data.state

  Args:
      test_data: Test data which describes the test and contains cached objects.
      technology: RF technology
      add_loss_to_measurement: Bool flag which is used to add loss measurements.
  """
  file_name = test_data.state['station_loss']['station_loss_file']
  technology_loss_table = rf_builder.rf_loss_manager.query(
    file_name=file_name,
    technology=technology
  )

  filtration = technology_loss_table['instrument_connector'] != ''
  technology_loss_table = technology_loss_table[filtration]

  if technology_loss_table.empty is True:
    raise ValueError(f'Can not get {technology} loss table from {file_name}')
  if 'technology_loss_table' not in test_data.state['station_loss']:
    test_data.state['station_loss']['technology_loss_table'] = \
      {technology: technology_loss_table}
  else:
    test_data.state['station_loss']['technology_loss_table'][
      technology] = technology_loss_table

  if add_loss_to_measurement is True:
    if 'fixture_antenna' in technology_loss_table:
      loss_measurement_list = \
        list(
          'RF_path_loss_' + technology_loss_table['technology'] + '_' + \
          technology_loss_table['path_direction'] + '_' + \
          technology_loss_table['antenna_connector'] + '_' + \
          technology_loss_table['fixture_antenna'] + '_' + \
          technology_loss_table['instrument_connector'] + '_' + \
          technology_loss_table['center_freq'].astype(float).round(
            3).astype(str) + 'MHz'
        )
    else:
      loss_measurement_list = \
        list(
          'RF_path_loss_' + technology_loss_table['technology'] + '_' + \
          technology_loss_table['path_direction'] + '_' + \
          technology_loss_table['antenna_connector'] + '_' + \
          technology_loss_table['instrument_connector'] + '_' + \
          technology_loss_table['center_freq'].astype(float).round(
            3).astype(str) + 'MHz'
        )
    loss_value_list = technology_loss_table['loss_value'].to_list()
    loss_measurement_value_dict = dict(
      zip(loss_measurement_list, loss_value_list))
    for added_measurement_name, value in loss_measurement_value_dict.items():
      add_measurement(test_data=test_data,
                      added_measurement_name=added_measurement_name,
                      value=value)


def get_rf_path_loss_table(test_data):
  """
  Get full rf path loss_table and save it in test_data.state

  Args:
      test_data: Test data which describes the test and contains cached objects.
  """
  file_name = test_data.state['station_loss']['station_loss_file']
  loss_table = rf_builder.rf_loss_manager.query(
    file_name=file_name
  )
  if loss_table.empty is True:
    raise ValueError(f'Can not get loss table from {file_name}')
  if 'rf_path_loss' not in test_data.state['station_loss']:
    test_data.state['station_loss']['rf_path_loss'] = loss_table


def json_load(file_path: str) -> OrderedDict:
  """Loads JSON data from a file while preserving order.

  Args:
    file_path: The path to the JSON file.

  Returns:
    An OrderedDict containing the JSON data.
  """
  with open(file_path, 'r', encoding='utf-8') as f:
    return json.load(f, object_pairs_hook=OrderedDict)


def add_measurement(test_data, added_measurement_name, value,
                    validators=None):
  """Adds a measurement to the test data.

  Args:
    test_data: An object containing test data.
    added_measurement_name: The name of the measurement to add.
    value: The measured value.h
    validators: default is None and will use csv_limit.ValidatorWithLimitFile.
  """
  test_logger = get_test_loggers(test_data)
  try:
    measurement = Measurement(name=added_measurement_name)
    if not validators:
      validators = [csv_limit.ValidatorWithLimitFile(
        limit_manager=mars.limit_manager,
        test_mode=station.config.station_mode,
        phase_name=test_data.phase_name,
        meas_name=added_measurement_name,
        is_scof_limit=False
      )]
    for validator in validators:
      measurement.attach_validator(validator=validator)
    measurement.scof_on = test_data.dut_info.scof_on
    measurement.measured_value.set(value=value)
    measurement.Validate()
    test_data.AddMeasurement(measurement)
  except Exception as error:
    test_logger.error('Failed to add %s: %s',
                      added_measurement_name, str(error))
    raise ValueError(
      f'Failed to add {added_measurement_name}: {str(error)}') from error


def write_test_record_to_csv(test_data):
  """Writes test record data to a csv file

  Args:
    test_data: An object containing test data.
  """
  # pylint: disable=protected-access
  test_logger = get_test_loggers(test_data)
  test_record = test_data._dut_state.test_record
  top_info = {
    'Mode': station.config.station_mode,
    'Device_ID': test_data.dut_info.dut_id,
    'Device_Config': test_data.dut_info.device_config,
    'Build_Phase': test_data.dut_info.build_phase,
    'Software_Version': test_data.metadata.get('software_version', ''),
    'Test_Version': station_build_lib.test_version,
    'Station_ID': station.identity.station_id,
    'Start_Time': convert_ms_to_strftime(test_data.start_time),
    'Test_Name': station.identity.station_name,
    'Test_Status': test_data.GetTestFinalResult(),
  }
  test_logger.info('test_info:\n%s', top_info)

  measurement_data_list = []
  for phase_name, phase_data in test_record.items():
    for idx, measurement in enumerate(phase_data.measurements):
      if idx == 0:
        phase_info = {
          'Phases_Name': phase_name,
          'Phases_Execution_Time_Sec': (
            phase_data.end_time_millis - phase_data.start_time_millis) / 1000,
          'Measurements_Name': '',
          'Value': '',
          'Measurement_Status': '',
          'Validator': '',
        }
        measurement_data_list.append(phase_info)
      measurement_data = {
        'Phases_Name': phase_name,
        'Phases_Execution_Time_Sec': '',
        'Measurements_Name': measurement.name,
        'Value': measurement.measured_value,
        'Measurement_Status': measurement.outcome,
        'Validator': str(list(measurement.validators)[0]),
      }
      measurement_data_list.append(measurement_data)

  station_name = station.identity.station_name
  csv_report_folder = os.path.join(log_dispatcher.DEFAULT_ROOT_FOLDER,
                                   station_name,
                                   f'slot_{test_data.async_dut_index}',
                                   'csv_report')
  os.makedirs(csv_report_folder, exist_ok=True)
  file_name = f'{test_data.dut_info.dut_id}_' \
              f'{test_data.GetTestFinalResult()}_' \
              f'{station.config.station_mode}_' \
              f'{test_data.start_time}.csv'
  csv_report_file_path = os.path.join(csv_report_folder, file_name)

  with open(csv_report_file_path, 'w', newline='', encoding='utf-8') as csvfile:
    writer = csv.writer(csvfile)
    for info, value in top_info.items():
      writer.writerow([info, value])

    writer.writerow([100 * '*'])

    fieldnames = ['Phases_Name', 'Phases_Execution_Time_Sec',
                  'Measurements_Name', 'Value', 'Measurement_Status',
                  'Validator']
    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(measurement_data_list)


def show_pop_window(
    test_data,
    message: str,
    title: Union[str, None] = None,
    message_style: Union[dict, None] = None,
    left_btn_msg: Union[str, None] = None,
    right_btn_msg: str = 'OK',
    win_type: str = 'web-dialog',
    timeout_s: float = 30.0,
    **kwargs
):
  """Show pop-up window in the upper framework (Mars).

  Args:
    test_data: Test data.
    message: Window message.
    title: Window title.  Default is None which does not display any title.
    message_style: Dictionary of styles for the message text.  Set to None to
      use default settings.  Below are style items for the dictionary:
        font_size: Font size.
        font_weight: Font weight.
        font_color: Font color.
      Ex: {'font_size': '30px', 'font_weight': 'normal', 'font_color': 'red'}
    left_btn_msg: Left button message.  Set to None to hide left button.
    right_btn_msg: Right button message.  Note, right button is always
      displayed.
    win_type: Pop-up window type.  See Mars for latest window types.
      window types: web-dialog, web-input, web-select and web-image.
    timeout_s: Timeout in seconds to display the window.
    **kwargs: Keyword arguments for specific window types such as for
      web-image.  See Mars code link above for details on these kwargs.
  """
  test_logger = get_test_loggers(test_data)
  test_logger.info('Showing pop up window with message: %s', message)
  if message_style is None:
    message_style = {
      'font_size': '30px', 'font_weight': 'bold', 'font_color': 'black'
    }
  if title is None:
    title = ''
  kwargs['title'] = f'DUT slot {test_data.async_dut_index}: {title}'
  kwargs['message'] = message
  kwargs['message_style'] = message_style
  kwargs['show_left_btn'] = not bool(left_btn_msg is None)
  kwargs['left_btn_msg'] = left_btn_msg
  kwargs['right_btn_msg'] = right_btn_msg
  user_resp = test_data.ShowPopWindow(
    win_type=win_type, template_args=kwargs, timeout_s=timeout_s
  )
  test_logger.info(
    'Closed pop up window after getting User response: %s.', user_resp
  )


def set_redirect_logger(
    test_data,
    name: Union[str, None] = None,
) -> logging.Logger:
  """Set a redirected test logger instance into mars test_data.

  Args:
    test_data: mars test data instance
    name: Logger name. This is the lookup name to get the logger.
  """
  if name is None:
    name = f'{_test_logger_name}{test_data.async_dut_index}'
  logger = logging.getLogger(name)
  logger.setLevel(logging.INFO)
  test_data.state[name] = logger
  return logger


def get_child_logger(
    parent_logger,
    name: str,
) -> logging.Logger:
  """Create and get a child logger instance and attach to the parent logger.

  Args:
    parent_logger: Parent logger instance.
    name: Child logger name.
  """
  child_logger = logging.getLogger(name)
  child_logger.setLevel(logging.INFO)
  child_logger.addHandler(parent_logger)
  return child_logger


def get_test_loggers(
    test_data,
    name: Union[str, None] = None,
) -> logging.Logger:
  """Access test logger instance from mars test_data.

  Args:
    test_data: mars test data instance
    name: Logger name. This is the lookup name to get the logger.
  """
  if test_data is None:
    raise ValueError('test_data is None')

  if name is None:
    name = f'{_test_logger_name}{test_data.async_dut_index}'
  if name in test_data.state:
    return test_data.state[name]
  else:
    return test_data.logger


def make_archive(zip_file_name: str, root_dir: Union[str, None] = None):
  ''' archive the root_dir folder to zip file.
  rgs:
    zip_file_name: zip file name to archive.
    root_dir: folder directory to be archived.
  '''
  shutil.make_archive(
    base_name=zip_file_name, format='zip', root_dir=root_dir
  )
  return f'{zip_file_name}.zip'

def attach_test_logs(test_data):
  log_file = log_dispatcher.dispatch(
    slot=test_data.async_dut_index,
    sn=test_data.dut_sn,
    timestamp_msec=test_data.start_time,
    sub_folders=[station.identity.station_name],
    file_sub_names=[
      test_data.GetTestFinalResult(), station.config.station_mode
    ],
  )
  # attach the log file since we are not uploading the log from .json file.
  if log_file:
    test_data.AttachFromFile(log_file,
                             zip_enable=True,
                             movefile=False)


def remove_files(logger=None, days_threshold=30):
  """
  Removes log files and empty directories older than a specified number of days.
  """
  for root, folders, files in os.walk(log_dispatcher.DEFAULT_ROOT_FOLDER):
    for file in files:
      file_path = os.path.join(root, file)
      try:
        file_modified_time = os.path.getmtime(file_path)
        modified_datetime = datetime.fromtimestamp(file_modified_time)
        file_last_modified_elapsedtime = datetime.now() - modified_datetime
        if file_last_modified_elapsedtime > timedelta(days=days_threshold):
          os.remove(file_path)
      except OSError as e:
        if logger is not None:
          logger.error(f'Error removing file {file_path}: {e}')
        continue

    # remove the empty dir
    for folder in folders:
      folder_path = os.path.join(root, folder)
      try:
        if not os.listdir(folder_path):
          os.rmdir(folder_path)
      except OSError as e:
        if logger is not None:
          logger.error(f'Error removing directory {folder_path}: {e}')
        continue


def calculate_file_hash(test_data, filepath, hash_algorithm='sha256',
                        buffer_size=65536):
  """
  Calculates the hash of a file.

  Args:
    filepath (str): The path to the file.
    hash_algorithm (str): The hashing algorithm to use
    (e.g., "md5", "sha1", "sha256"). Defaults to "sha256".
    buffer_size (int): The size of the chunks to read from the file.
                       Defaults to 65536 bytes (64KB).

  Returns:
    str: The hexadecimal representation of the file's hash,
         or None if the file is not found or an error occurs.
  """
  hasher = hashlib.new(hash_algorithm)
  test_logger = get_test_loggers(test_data)
  try:
    with open(filepath, 'rb') as f:  # Open file in binary read mode
      while True:
        data_chunk = f.read(buffer_size)
        if not data_chunk:
          break
        hasher.update(data_chunk)
    return hasher.hexdigest()
  # pylint: disable=broad-except
  except Exception as e:  # Optional: A fallback for truly unexpected errors
    test_logger.error(f'An unexpected error occurred while processing '
                      f'"{filepath}": {e}')
    return None


def mhz_to_hz(mhz_value):
  hz_value = int(Decimal(str(mhz_value)) * Decimal('1000000'))
  return hz_value
