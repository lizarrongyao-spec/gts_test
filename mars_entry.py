"""
Mars entry file that is used to initialize all of the setting
for any modules in Dragonfly.
"""
from mars.context import station
from mars.input.test_plan_manager import TestPlanManager
from mars.names import Test
import atexit
import station_build_lib
import mars_config_callback
from utilities.clean_mars_config import clean_mars_config_files
# from cte_test.common.test_phases import gui

station_build_lib.load()
mars_config_callback.load()

def main():
  """
  Main entry point.

  """
  print("this is mars_entry")
  station.config.working_dir = station_build_lib.used_planner_lib
  #clean_mars_config_files()
  # test_plan_mgr = TestPlanManager(use_full_module_path=True)
  test_plan_mgr = TestPlanManager()
  test_plan_mgr.register_portable_methods(
      'cte-common-test-phases-android',
      'cte_test.common.test_phases.android',
  )
  if station_build_lib.cell_testing_required:
    test_plan_mgr.register_portable_methods(
        'cte-rf-test-phases-cellular',
        'cte_test.rf.test_phases.cellular.tests',
    )
  if station_build_lib.wbt_testing_required:
    test_plan_mgr.register_portable_methods(
        'cte-rf-test-phases-wbt-brcm',
        'cte_test.rf.test_phases.wbt_brcm',
    )
  if station_build_lib.gnss_testing_required:
    test_plan_mgr.register_portable_methods(
        'cte-rf-test-phases-gnss',
        'cte_test.rf.test_phases.gnss.tests',
    )

  test_plan_mgr.load_phase_plan(
      path=station_build_lib.config_yaml_dict['phase_plan'],
      phase_info_gen=station_build_lib.phase_info_builder,
      meas_info_gen=station_build_lib.measurement_info_builder)
  
  phase_info_list = test_plan_mgr.build_test_phases_from_phase_plan()
  test_plan_mgr.register_class_method(station_build_lib.used_planner_lib)

  test = Test(
      *phase_info_list,
      test_description='dragonfly',
      test_version=station_build_lib.test_version,
      non_prod_dut_info={'build_phase': 'PROTO', 'device_config': 'DEFAULT'},
  )

  test.Configure(
      init_function=mars_config_callback.init,
      teardown_function=mars_config_callback.teardown,
      clean_function=mars_config_callback.cleanup,
      test_trigger=mars_config_callback.auto_start,
  )

  test.SetLimitFile(limit_file=station_build_lib.limit_file_path)

  # gui.activate_keyboard_listener(station.config.station_mode)

  test.StartExecution(
      test_start=mars_config_callback.test_start,
      test_start_scan=mars_config_callback.test_start,
  )
  atexit.register(mars_config_callback.destroy)
  return test
