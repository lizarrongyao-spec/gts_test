"""Common RF builder to load various config files."""
from mars.context import station
from utilities.rf_connector_map_manager import RFConnectorMapManager
from utilities.rf_loss_manager import RFLossManager
from utilities import toolkits
import station_build_lib
import os
import pandas as pd
import re

dut_rf_serial_port = None
modem_logging_port = None
rf_connector_map_manager = None
RF_CHANNELS_MAP = None
rf_loss_manager = None

antenna_tune_code_table_dict = {}
dut_rf_config_dict = {}
rf_equip_config_dict = {}
LOSS_MEASURE_NAME = 'Calibrated_PathLoss'


def load():
  """Load required start-up files for RF to build test phase, measurements, etc.
  """
  global rf_connector_map_manager, RF_CHANNELS_MAP, rf_loss_manager
  global antenna_tune_code_table_dict

  build_cache = True
  if station.config.station_mode.lower() == 'calibration':
    build_cache = False

  rf_connector_map_manager = RFConnectorMapManager(
    file_path=station_build_lib.config_yaml_dict['rf_connector_map_file'])

  station_loss_file_name = os.path.basename(
    station_build_lib.config_yaml_dict['station_loss_file'])
  if station.config.station_mode.lower() == 'calibration':
    estimated_loss_file_name = os.path.basename(
      station_build_lib.config_yaml_dict['estimated_loss_file'])

    file_name_pattern = (re.sub(r'<.*?>', '.*', estimated_loss_file_name) +
                         '|' +
                         re.sub(r'<.*?>', '.*', station_loss_file_name)
                         )
  else:
    file_name_pattern = re.sub(r'<.*?>', '.*', station_loss_file_name)

  rf_loss_manager = RFLossManager(
    rf_connector_map_manager=rf_connector_map_manager,
    folder_path=station_build_lib.config_yaml_dict['loss_root'],
    loss_offset_file=station_build_lib.config_yaml_dict.get(
      'station_loss_offset_file'),
    file_name_pattern=file_name_pattern,
    build_cache=build_cache
  )

  if 'rf_channels_map_file' in station_build_lib.config_yaml_dict:
    RF_CHANNELS_MAP = toolkits.json_load(
      file_path=station_build_lib.config_yaml_dict['rf_channels_map_file']
    )

  if station_build_lib.config_yaml_dict.get('antenna_tune_code_file'):
    antenna_tune_code_file_path = station_build_lib.config_yaml_dict[
      'antenna_tune_code_file']
    antenna_tune_code_file_name = os.path.basename(antenna_tune_code_file_path)
    antenna_tune_code_folder_path = os.path.dirname(antenna_tune_code_file_path)
    for file_name in os.listdir(antenna_tune_code_folder_path):
      if re.match(re.sub(r'<.*?>', '.*', antenna_tune_code_file_name),
                  file_name):
        antenna_tune_code_table_dict[file_name] = {}
        file_path = os.path.join(antenna_tune_code_folder_path, file_name)
        file_df = pd.read_csv(file_path, encoding='utf-8')
        antenna_tune_code_table_dict[file_name]['df'] = file_df
        antenna_tune_code_table_dict[file_name]['cmd_list_cache'] = {}
        antenna_tune_code_table_dict[file_name]['check_value_list_cache'] = {}
  else:
    antenna_tune_code_table_dict = {}
