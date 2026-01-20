from typing import Dict, List, Any, Union, Tuple
from cte_test.rf.test_phases.cellular.tests import rf_test
from cte_test.common.lib.toolkit.rf import defines as rf_def
from cte_test.common.lib.toolkit.rf.wifi import defines as wifi_def
from cte_test.rf.test_phases.wbt_brcm import wifi_v3
from cte_test.common.test_phases.universal import decorators
from cte_test.rf.test_phases.wbt_brcm import parameter_parser
from cte_test.rf.test_phases.wbt_brcm import handler
from station_run_lib.rf_base import RfBase
import time

class WIFITest(wifi_v3.WIFITestV3):
  """WIFITest test functions."""

  def __init__(self):
    pass
  
  @decorators.pre_post_test_phase_tasks(
      cleanup_func=None, except_on_error=False
  )
  def gts_verify(self, test_data, method_params: Dict[str, str]) -> Dict[str, any]:
    """WiFi GTS Verify test phase.

        Args:
            test_data:  Data for running this test phase.
            method_params:  Parameters for this test phase function.

        Returns:
            Dictionary of the measurement results where key is the measurement name
            and the value is the measurement result.
    """
    test_data.logger.info(f'Running phase:{test_data.phase_name}')
    test_data.logger.info(f'test WIFITest.gts_verify:{test_data.dut_index}')

    rf_equip = test_data.state.get('rf_equip', None)
    dut = test_data.state.get('dut', None)
    path_manager = test_data.state['path_manager']

    args = parameter_parser.WIFITxParameter(method_params, path_manager)
    channel = parameter_parser.ch_translate(args.channel)
    wifi_core = method_params.get('wifi_core')
    tbt_trigger_level = method_params.get('TBT_trigger_level')
    delay_ms = method_params.get('delay_ms')
    puncturing_pattern = method_params.get('puncturing_pattern')

    # equipment parameters
    measurements = [
        wifi_def.TxMeasurementType.POWER,
        wifi_def.TxMeasurementType.EVM,
        wifi_def.TxMeasurementType.SPECTRUM_FLATNESS,
        wifi_def.TxMeasurementType.FREQUENCY_ERROR,
        wifi_def.TxMeasurementType.SYMBOL_CLOCK_ERROR,
        wifi_def.TxMeasurementType.LO_LEAKAGE,
        wifi_def.TxMeasurementType.SPECTRUM_EMISSIONS_MASK,
        wifi_def.TxMeasurementType.OCCUPIED_BANDWIDTH,
    ]

    # Get the test case RF path to use
    test_path = handler.PathHandler.get_test_path(
        path_manager=path_manager,
        band=args.band.value,
        dut_tx_path=str(args.chain),
        technology=rf_def.Technology.WIFI.name,
        station_rf_path_scheme=args.station_rf_path_scheme,
    )

    # Get test RF equipment RF port to use
    rf_port = handler.PathHandler.get_rf_port(
        test_data=test_data,
        technology=rf_def.Technology.WIFI,
        band=args.band.value,
        rf_path=str(args.chain),
        rf_direction=rf_def.RfDirection.UPLINK,
        station_rf_path_scheme=args.station_rf_path_scheme,
    )

    # Assign station RF path loss values in RF equipment if station RF path
    # scheme has changed
    # self.instrument_assign_rf_path_loss(
    #     test_data=test_data, technology=rf_def.Technology.WIFI,
    #     station_rf_path_scheme=wifi_parameter.station_rf_path_scheme,
    #     force_assign=False
    # )

    # # Config RF SCU if defined
    # self.rf_scu_config(
    #     test_data=test_data, technology=rf_def.Technology.WIFI,
    #     band=args.band.value, rf_path=str(args.chain),
    #     rf_direction=rf_def.RfDirection.UPLINK,
    #     station_rf_path_scheme=args.station_rf_path_scheme
    # )
    
    # Setup RF test equipment for measuring WIFI Tx signal
    rf_equip.wifi.set_rf_port(rf_port)
    rf_equip.wifi.set_band(band=args.band)
    rf_equip.wifi.set_standard(standard=args.standard)
    rf_equip.wifi.set_channel(channel=channel)
    rf_equip.wifi.set_tx_expected_power(power_dbm=args.power_level)
    rf_equip.wifi.set_bandwidth(bandwidth_mhz=args.bandwidth)
    rf_equip.wifi.set_data_rate(data_rate=args.data_rate)
    if args.ru_index is not None:
      rf_equip.wifi.set_ru_index(int(args.ru_index))
    rf_equip.wifi.set_trigger_timeout(timeout_s=5)
    rf_equip.wifi.enable_measurements(measurements)
    rf_equip.wifi.config()

    # Setup DUT to transmit WIFI signal
    dut.rf.wifi.setup()
    dut.rf.wifi.broadcom.set_adapter_name(adapter_name=wifi_core)
    if args.ru_index is not None and tbt_trigger_level is not None:
      dut.rf.wifi.set_ru_index(int(args.ru_index))
      dut.rf.wifi.broadcom.enable_tbt_trig_rssi()
    if puncturing_pattern is not None:
      dut.rf.wifi.broadcom.set_puncturing_pattern(int(puncturing_pattern))
    dut.rf.wifi.set_band(args.band)
    dut.rf.wifi.set_standard(args.standard)
    dut.rf.wifi.set_power_level(args.power_level)
    dut.rf.wifi.set_channel(channel)
    dut.rf.wifi.set_bandwidth(args.bandwidth)
    dut.rf.wifi.set_chain(args.chain)
    dut.rf.wifi.set_data_rate(args.data_rate)
    dut.rf.wifi.config(except_on_error=True)

    if delay_ms is not None:
      time.sleep(float(delay_ms) / 1000.0)
    
    # RZ1800 config
    RfBase.rz1800_switch_config(test_data=test_data)

    # Run RF equipment TX measurement if specified
    print("starting GTS test")
    csv_dir = RfBase.build_csv_dir(test_data, args=args)
    results = {}   
    meas_info_list = RfBase.gts_test(
      test_data=test_data,
      args=args,
      rf_equip=rf_equip,
      log_dir_path=csv_dir
    )
    results.update(meas_info_list)
  
    rf_equip.wifi.teardown()
    dut.rf.wifi.teardown()

    return results

  @decorators.pre_post_test_phase_tasks(
      cleanup_func=rf_test.error_cleanup, except_on_error=False
  )
  def dut_teardown(
      self, test_data, method_params: Dict[str, str]
  ) -> Dict[str, Any]:
    """DisConnect DUT for specified technology.

    Args:
      test_data: Mars PhaseData instance.
      method_params: method parameters from mars test planner.

    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    return super().dut_disconnect(test_data, method_params)
  
  @decorators.pre_post_test_phase_tasks(
      cleanup_func=None, except_on_error=False
  )
  def instrument_teardown(
      self, test_data, method_params: Dict[str, str]
  ) -> Dict[str, Any]:
    """DisConnect instrument for specified technology.

    Args:
      test_data: Mars PhaseData instance.
      method_params: method parameters from mars test planner.

    Returns:
      A Dict that include all of the measurement value
      Example:
        {'meas_1_key': 'meas_1_value'}
    """
    return super().instrument_disconnect(test_data, method_params)