"""Define how to build the dragonfly script"""
import inspect
import os
import sys
from frozendict import frozendict
import yaml
from mars import conf
from mars.context import station
from utilities import phase_plan_translator
import station_build_lib
from cte_test.common.lib.logging import log_dispatcher
from cte_test.common.lib.toolkit import dict_tools
from cte_test.rf.test_phases.cellular import cell_setup
from cte_test.rf.test_phases.wbt_brcm import wbt_setup
from cte_test.rf.test_phases.gnss.utils import rf_path_map as gnss_path_map
from station_build_lib import rf_builder
from station_drivers.driver_manager import DriverManager
import station_build_lib.version_builder.builder as version_builder


_dragonfly_root = os.path.dirname(os.path.dirname(__file__))
used_planner_lib = os.path.abspath('station_run_lib')
phase_plan_path = None
limit_file_path = None
test_version = ''
measurement_info_builder = None
phase_info_builder = None
config_yaml_dict = {}
virtual_mode = None

# Flags indicating if groups of wireless technologies are required to test
cell_testing_required = False
wbt_testing_required = False
gnss_testing_required = False

rz1800_path_loss_file = None
driver_manager = None

build_logger = log_dispatcher.create_logger(
    name='cte_builder',
    file_name='build.log',
)

def get_func_info(func):
  """A decorator of logging running func_info which includes file
  path and function name"""
  def f(*args, **kwargs):
    func_info = f'{os.path.abspath(inspect.getfile(func))} ' \
                f'"def {func.__name__}"'
    build_logger.info('Starting run %s', func_info)
    result = func(*args, **kwargs)
    build_logger.info('Finishing run %s', func_info)
    return result
  return f


@get_func_info
def load():
  """Loads the phase info builder and measurement info builder."""
  _pre_load()
  global measurement_info_builder, phase_info_builder
  global config_yaml_dict, driver_manager

  if station.config.station_mode.lower() == 'calibration':
    station_loss_file = station_build_lib.estimated_loss_file
  else:
    station_loss_file = station_build_lib.station_loss_file
  if cell_testing_required:
    cell_setup.load(
        station_info=station,
        rf_connector_map_file_path=station_build_lib.rf_connector_map_file,
        rf_channels_map_file_path=station_build_lib.rf_channels_map_file,
        station_rf_pathloss_file_path=station_loss_file,
        naming_format=station_build_lib.phase_meas_name_format,
    )
  if wbt_testing_required:
    wbt_setup.load(
        station_info=station,
        rf_connector_map_file_path=station_build_lib.rf_connector_map_file,
        station_rf_pathloss_file_path=station_loss_file,
    )
  if gnss_testing_required:
    # Load RF connector map and RF pathloss file here since we need this info to
    # build test phase/measurement names with RF path antenna name
    gnss_path_map.RfPathHelper.load_path_loss(
        test_data=None,
        connector_map_file_path=station_build_lib.rf_connector_map_file,
        station_loss_file_path=station_loss_file
    )
    
  from station_build_lib.phase_info_builder import builder as phase_builder
  from station_build_lib.measurement_info_builder import builder as measurement_builder
  phase_info_builder = phase_builder.phase_info_gen
  measurement_info_builder = measurement_builder.meas_info_gen
  rf_builder.load()
  # set config_yaml_dict to be frozendict(immutable) in the end of load function
  config_yaml_dict = frozendict(config_yaml_dict)
  driver_manager = DriverManager(config_yaml_dict)

# pylint: disable=import-outside-toplevel
@get_func_info
def _pre_load():
  """Loads the parser to check user config setting during loading the module."""
  global config_yaml_dict, phase_plan_path, test_version
  global virtual_mode, rz1800_path_loss_file

  with open(station.config.config_path, 'r', encoding='utf-8') as config_yaml:
    config_yaml_dict = yaml.safe_load(config_yaml)

  # Load any defined secondary config yaml file and override main config yaml
  # file parameters with ones defined in secondary config yaml file
  update_config_with_secondary_config(config_yaml_dict)
  # Re-update Mars config with any merged in secondary yaml values
  conf.LoadFromDict(config_yaml_dict, _override=True, _allow_undeclared=True)

  declare_conf_from_config_yaml()

  if config_yaml_dict.get('phase_plan_translation', False) is True:
    phase_plan_path = phase_plan_translator_execute(
      phase_plan=config_yaml_dict['phase_plan'])
    conf.Load(phase_plan=phase_plan_path)
    config_yaml_dict['phase_plan'] = phase_plan_path

  virtual_mode = config_yaml_dict.get('virtual_mode', False)
  if 'rz1800' in config_yaml_dict:
    rz1800_path_loss_file = config_yaml_dict['rz1800']['path_loss_file']
    print(rz1800_path_loss_file)
  test_version = version_builder.version()


@get_func_info
def declare_conf_from_config_yaml() -> None:
  """
  1. Auto declare the fields in config_yaml
  2. Set these fields as attributes to station_build_lib(this module itself)
  """
  global config_yaml_dict, phase_plan_path, limit_file_path
  for field in list(config_yaml_dict.keys()):
    if field[0].isupper():
      # Mars conf parameter must start with lower-case letter; so skip any that
      # start with upper-case which may be used for CTE common resource drivers
      continue
    conf.Declare(field, field)
    if field in ['phase_plan']:
      phase_plan_path = conf.phase_plan
    elif field in ['limit_file']:
      limit_file_path = conf.limit_file
    else:
      setattr(sys.modules[__name__], field, getattr(conf, field))


@get_func_info
def phase_plan_translator_execute(phase_plan: str) -> str:
  """
  translate phase_plan to mars_formatted phase_plan
  """
  global config_yaml_dict
  run_combination_in_phase_plan_column_list = config_yaml_dict.get(
    'run_combination_in_phase_plan', []
  )
  test_sort_conditions_file_path = config_yaml_dict.get(
    'test_sort_conditions_file_path')
  build_logger.info(
    'Starting translate phase_plan: %s to mars required format', phase_plan
  )
  try:
    translated_phase_plan_path = phase_plan_translator.execute(
      files_path=phase_plan,
      run_combination_column_list=run_combination_in_phase_plan_column_list,
      test_sort_conditions_file_path=test_sort_conditions_file_path)
  except ValueError as err:
    build_logger.info(str(err))
    raise
  build_logger.info(
    'Finishing translate '
    'phase_plan:%s to %s', conf.phase_plan, translated_phase_plan_path)
  return translated_phase_plan_path


def update_config_with_secondary_config(config_data: dict):
  """Update main config data with secondary config data.

  Config parameter values defined in a secondary config YAML file will be set
  back into the main config data dictionary that was loaded from the station
  main YAML file.  This is used to allow individual stations to be able to
  have unique equipment addressing if needed while preserving other parameters
  in the main config data.  This is also useful for lab stations to have their
  own unique equipment setup that is different from production stations.

  Warnings:
    The passed in config_data dictionary will be updated with parameters defined
    in the secondary config YAML file.

  Args:
    config_data: Original station main config data from its station YAML file.
  """
  secondary_yaml_file_path = config_data.get('secondary_yaml_file_path', None)
  if secondary_yaml_file_path is None:
    return
  secondary_yaml_file_path = os.path.expanduser(secondary_yaml_file_path)
  if not os.path.exists(secondary_yaml_file_path):
    return
  with open(secondary_yaml_file_path, 'r') as config_file:
    secondary_config_data = yaml.safe_load(config_file)
  dict_tools.merge_dict(config_data, secondary_config_data, True)
