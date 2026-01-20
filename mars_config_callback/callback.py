"""Mars callback functions."""
import time
import station_build_lib
import station_run_lib
import threading
import traceback
from cte_test.common.communication import adb
from cte_test.common.lib.logging import log_dispatcher
from cte_test.common.tools.mock_util import mock_station
from cte_test.rf.test_phases.cellular import cell_callback
from cte_test.rf.test_phases.cellular import cell_setup
from cte_test.rf.test_phases.wbt_brcm import wbt_callback
from cte_test.rf.test_phases.gnss import gnss_callback
# from cte_test.common.test_phases import gui
from station_run_lib.dut_operation import DesenseAggressor
from station_run_lib.dut_operation import pathloss_sku
from station_run_lib.dut_operation import DeviceClean
from station_build_lib import DriverManager
from mars.context import station
from mars import conf

_IS_ATTACHED = True
shielding_box_list = {}

print("this is callback")

def init(logger, async_index):
  """
  Initialize a group of DUTs before starting testing for the group.

  For multiple async DUT test groups, each group will have its own init call.

  Args:
    logger: Logger for init phase only.
    async_index: The asynchronous test group# to which this DUT belongs.

  Returns:
    True if the initialization succeed; otherwise, False.
  """
  print("this is callback - init")
  logger.info('Running init for DUT test group #%d...', async_index)
  status = True
  if station_build_lib.cell_testing_required:
    status = cell_callback.init(logger=logger, async_index=async_index)
  if status and station_build_lib.wbt_testing_required:
    status = wbt_callback.init(logger=logger, async_index=async_index)
  if status and station_build_lib.gnss_testing_required:
    status = gnss_callback.init(logger=logger, async_index=async_index)
  return status


def setup(test_data):
  """
  Setup to start testing for a specific DUT.

  Args:
    test_data: The `PhaseData` object.

  Returns:
    The SN of the DUT, if None or empty string is returned,
     the DUT will get error and stop test.
  """
  print("this is callback - setup")

  test_data.logger.info(
      'Running setup before testing DUT at testing index %s...',
      test_data.async_dut_index
  )

  sn = None

  test_data.logger.info('Config data:  %s', station_build_lib.config_yaml_dict)
  product_chipset = station_build_lib.config_yaml_dict['product_chipset']

  if hasattr(station_build_lib, 'virtual_mode'):
    mock_station.station_config_to_mock(station_build_lib.virtual_mode)

  # Setup the shielding box
  rf_shield_box_using = station_build_lib.config_yaml_dict.get('rf_shield_box_using', None)
  if rf_shield_box_using == "rz1800":
    station_build_lib.driver_manager.build_driver(test_data, 'rf_shield_box', True, rf_shield_box_using)
    test_data.state['rf_shield_box'] = "rz1800"
  else:
    # if test_data.async_dut_index in shielding_box_list:
    #     rf_shield_box = shielding_box_list[test_data.async_dut_index]
    # else:
    #     async_index = test_data.async_dut_index.split('-')[0]
    #     rf_shield_box = cell_setup.rf_shield_box_setup(test_data.logger, async_index)
    #     shielding_box_list[f'{async_index}-0'] = rf_shield_box
    #     test_data.state['rf_shield_box'] = rf_shield_box
    raise NotImplementedError(f'RF shield box equipment {rf_shield_box_using} is not supported.')

  log_dispatcher.setup(slot=test_data.async_dut_index, logger=test_data.logger)
  try:
    # Create the ADB manager if its not been created yet
    if station_run_lib.adb_manager is None:
      station_run_lib.adb_manager = adb.AdbManager(
          config_dict=station_build_lib.config_yaml_dict,
          config_path=None,
    )
     
    dut = None
    station_loss_file, estimated_loss_file = pathloss_sku(test_data)

    if station_build_lib.cell_testing_required:
      dut, sn = cell_callback.setup(
        test_data=test_data,
        dut=dut,
        adb_manager=station_run_lib.adb_manager,
        product_group=station_build_lib.product_group,
        config_data=station_build_lib.config_yaml_dict,
        dut_adb_config_file_path=None,
        dut_rf_config_file_path=None,
        rf_equip_config_file_path=None,
        station_loss_file_path=station_loss_file,
        rf_connector_map_file_path=station_build_lib.rf_connector_map_file,
        estimated_loss_file_path=estimated_loss_file,
      )
    if station_build_lib.wbt_testing_required:
      dut, sn = wbt_callback.setup(
        test_data=test_data,
        dut=dut,
        adb_manager=station_run_lib.adb_manager,
        product_chipset=product_chipset['WIFI'],
        config_data=station_build_lib.config_yaml_dict,
        station_loss_file_path=station_loss_file,
        rf_connector_map_file_path=station_build_lib.rf_connector_map_file,
        estimated_loss_file_path=estimated_loss_file,
      )
    path_manager = test_data.state.get('path_manager')
    if station_build_lib.gnss_testing_required:
      dut, sn = gnss_callback.setup(
        test_data=test_data,
        dut=dut,
        adb_manager=station_run_lib.adb_manager,
        product_group=station_build_lib.product_group,
        config_data=station_build_lib.config_yaml_dict,
        dut_adb_config_file_path=None,
        dut_rf_config_file_path=None,
        rf_equip_config_file_path=None,
        station_loss_file_path=station_loss_file,
        rf_connector_map_file_path=station_build_lib.rf_connector_map_file,
        estimated_loss_file_path=estimated_loss_file,
      )
    if path_manager:
      test_data.state['path_manager'] = path_manager

  except Exception as error: # pylint:disable=broad-except
    sn = None  #  Set to None which is how Mars knows the setup failed
    tb = traceback.format_exc()
    error_message = f'{error}:    {tb}'
    print("callback - setup: ", error_message)
    test_data.logger.error(error_message)
  
  dut = test_data.state['dut']
  dut.cmd("adb shell stop autoshipmode")

  # change adb usb config
  if dut:
    get_usb_conf_cmd = 'getprop sys.usb.config'
    ret_usb_conf = dut.shell(command=get_usb_conf_cmd)
    test_data.logger.info(
        "Usb current config: {}".format(ret_usb_conf.stdout.strip())
    )
    if ret_usb_conf.returncode == 0 and 'diag' not in ret_usb_conf.stdout:
      set_usb_conf_cmd = 'setprop sys.usb.config diag,adb'
      ret = dut.shell(command=set_usb_conf_cmd)
      if ret.returncode != 0:
        test_data.logger.error("Set usb config FAIL")
      else:
        test_data.logger.info("Set usb config Successfully")
      time.sleep(5)

  test_data.logger.info(
      'Finished setup before testing DUT at testing index %s.',
      test_data.async_dut_index
  )

  test_data.state['dut_id'] = sn

  return sn


def auto_start(logger, async_index):
  """
  The global function to trigger the test.

  Check if the test group should start automatically

  Args:
    logger: Logger for auto_start only.
    async_index: The asynchronous test group to which this DUT belongs.

  Returns:
    If the initialization succeed. (True/False).
  """
  print("this is callback - auto_start")
  # logger.info('Running auto_start for DUT test group #%d...', async_index)
  # if f'{async_index}-0' not in shielding_box_list:
  #   shielding_box_list[f'{async_index}-0'] = (
  #     rf_shield_box_setup(logger, async_index))

  # if f'{async_index}-0' in shielding_box_list:
  #   rf_shield_box = shielding_box_list[f'{async_index}-0']
  #   rf_shielding_box_ready(rf_shield_box, logger, async_index)
  return True


def teardown(test_data):
  """Teardown a DUT test run.

  Teardown runs for each DUT in a multi-DUT testing scenario.

  Args:
    test_data: The `PhaseData` object.
  """
  print("this is callback - teardown")
  print(test_data.state)

  test_data.logger.info(
      'Starting test teardown after testing DUT at testing index %s...',
      test_data.async_dut_index
  )

  # DesenseAggressor().aggressor_off(test_data, {})
  dut = test_data.state.get("dut", None)
  if dut is not None:
    dut.cmd("adb shell start autoshipmode")
  
  # Teardown resource drivers
  teardown_resource_driver(test_data, 'dut')
  teardown_resource_driver(test_data, 'rf_equip')
  teardown_resource_driver(test_data, 'rf_scu')
  teardown_resource_driver(test_data, 'rf_shield_box')

  if station_build_lib.cell_testing_required:
    try:
      cell_callback.teardown(test_data)
    except:  # pylint: disable=bare-except
      test_data.logger.exception('Error during cellular teardown.')
  if station_build_lib.wbt_testing_required:
    try:
      wbt_callback.teardown(test_data)
    except:  # pylint: disable=bare-except
      test_data.logger.exception('Error during WiFi/Bluetooth teardown.')
  if station_build_lib.gnss_testing_required:
    try:
      gnss_callback.teardown(test_data)
    except:  # pylint: disable=bare-except
      test_data.logger.exception('Error during GNSS teardown.')

  summary_test_time(test_data)
  summary_test_result(test_data)
  # upload_failure_code(test_data)

  log_file = log_dispatcher.dispatch(
    slot=test_data.async_dut_index,
    sn=test_data.dut_sn,
    timestamp_msec=test_data.start_time,
    sub_folders=[station.identity.station_name],
    file_sub_names=[
      test_data.GetTestFinalResult(), station.config.station_mode
    ],
  )

  if log_file and _IS_ATTACHED:
    test_data.AttachFromFile(log_file, zip_enable=True, movefile=False)

  test_data.logger.info(
    'Finished test teardown after testing DUT at testing index %s.',
    test_data.async_dut_index
  )


def teardown_resource_driver(test_data, resource_name):
  """Teardown a resource driver.

  Args:
    test_data:  Test data which contains the resource driver object.
    resource_name:  Resource driver name (key in the test_data.state).
  """
  print("this is callback - teardown_resource_driver")
  resource_driver = test_data.state.get(resource_name, None)
  if resource_driver is not None:
    test_data.logger.info('Tearing down resource %s...', resource_name)
    try:
      resource_driver.teardown()
    except:  # pylint: disable=bare-except
      test_data.logger.exception(f'Error during {resource_name} teardown.')
    test_data.state.pop(resource_name)
    test_data.logger.info(
        'Tearing down resource %s has completed.', resource_name
    )


def cleanup(logger, async_index):
  """
  Cleanup a DUT test group at the end of the testing for that group.

  Cleanup runs once for each DUT testing group.

  Args:
    logger: Logger for cleanup phase only.
    async_index: The asynchronous test group to which this DUT belongs.
  """
  print("this is callback - cleanup")
  logger.info('Running cleanup for DUT test group #%d...', async_index)
  if station_build_lib.cell_testing_required:
    cell_callback.cleanup(logger=logger, async_index=async_index)
  if station_build_lib.wbt_testing_required:
    wbt_callback.cleanup(logger=logger, async_index=async_index)
  if station_build_lib.gnss_testing_required:
    gnss_callback.cleanup(logger=logger, async_index=async_index)

  if conf.device_clean_batch is not None:
      thread = threading.Thread(
          target=DeviceClean().clean_driver,
          args=(logger, async_index)
      )
      thread.start()

  logger.info('Finished cleanup for DUT test group #%d...', async_index)


def destroy():
  """
  Run any required cleanup just before closing Mars or reloading the script.

  Warnings:
    destroy does not know if this function was triggered from a reload script
    or Mars close; as a result, always perform any re-config needed for reload
    script even if Mars is closing since you do not know which task is being
    done.

    This callback has a 5 second timeout from Mars; as a result this callback
    must return within this 5 second timeout.
  """
  print("this is callback - destroy")
  if station_build_lib.cell_testing_required:
    cell_callback.destroy()
  if station_build_lib.wbt_testing_required:
    wbt_callback.destroy()
  if station_build_lib.gnss_testing_required:
    gnss_callback.destroy()


def summary_test_time(test_data):
  """
  Summary of test time and total test time
  """
  print("this is callback - summary_test_time")
  test_data.logger.info('=' * 100)
  test_data.logger.info('Summary of test time')
  test_data.logger.info('Phase\tStatus\tTime(msec)')
  test_data.logger.info(' ')

  dut_state = test_data._dut_state
  test_record = None
  if dut_state:
    test_record = dut_state.test_record
  if test_record:
    total_test_time = []
    for phase_name, test_results in test_record.items():
      for meas_item in test_results.measurements:
        outcome = meas_item.outcome
        test_time = meas_item.duration_ms
        total_test_time.append(test_time)
        test_data.logger.info(f'{phase_name}\t'
                              f'{outcome}\t'
                              f'{test_time}')
        break

    total_test_time = sum(total_test_time) / 1000
    test_data.logger.info(' ')
    test_data.logger.info(f'Total test time = {total_test_time}sec')


def summary_test_result(test_data):
  """
  Summary of test result information
  """
  print("this is callback - summary_test_result")
  test_data.logger.info('=' * 100)
  test_data.logger.info('Summary of test results')
  test_data.logger.info('Phase\tMeasurement\tResult\t'
                        'Validator\tStatus\tTime(msec)')
  test_data.logger.info(' ')

  dut_state = test_data._dut_state
  test_record = None

  if dut_state:
    test_record = dut_state.test_record

  if test_record:
    for phase_name, test_results in test_record.items():
      for meas_item in test_results.measurements:
        name = meas_item.name
        meas_value = meas_item.measured_value
        validator = meas_item.validators[0]
        outcome = meas_item.outcome
        test_time = meas_item.duration_ms
        test_data.logger.info(f'{phase_name}\t'
                              f'{name}\t'
                              f'{meas_value}\t'
                              f'{validator}\t'
                              f'{outcome}\t'
                              f'{test_time}')

  test_data.logger.info(' ')
  test_data.logger.info('=' * 100)


def upload_failure_code(test_data):
  """
  Upload failure code to GTK MES
  """
  print("this is callback - upload_failure_code")
  test_data.logger.info('=' * 100)
  test_data.logger.info('Upload failure code to GTK MES')
  first_fail_phase_name = None
  failure_code = None
  pass_outcome = 'PASS'
  skip_outcome = 'SKIP'

  overall_outcome = test_data.GetTestFinalResult()
  test_data.logger.info(f'overall_outcome: {overall_outcome}')

  try:
    if overall_outcome != 'PASS':
      outcomes_by_phase_name = test_data.GetTestResult()
      test_data.logger.info(f'outcomes_by_phase_name: {outcomes_by_phase_name}')

      for phase_name, phase_outcome in outcomes_by_phase_name.items():
        if phase_outcome not in (pass_outcome, skip_outcome):
          first_fail_phase_name = phase_name
          test_data.logger.info(f"first_fail_phase_name: {phase_name}")
          break

      phase_details = test_data.GetPhaseResult()

      if first_fail_phase_name:
        for phase_detail in phase_details:
          if phase_detail['name'] == first_fail_phase_name and phase_detail[
            'outcome'] != pass_outcome:
            test_data.logger.info(f'first_fail_phase_detail: {phase_detail}')

            for measurement in phase_detail['measurements']:
              if measurement['outcome'] not in (pass_outcome, skip_outcome):
                measurement_name = measurement['measurement']
                failure_code = f'[{first_fail_phase_name}]{measurement_name}'
                break

      if not failure_code:
        failure_code = 'unknown'
      test_data.logger.info(f'failure_code: {failure_code}')
      test_data.SetMetadata(failure_code=failure_code)
    else:
      test_data.logger.info('No failure.')

  except Exception as e:
    test_data.logger.info(e)

  test_data.logger.info(' ')
  test_data.logger.info('=' * 100)
