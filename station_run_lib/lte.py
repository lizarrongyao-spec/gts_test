from typing import Dict, List, Any, Union, Tuple

from cte_test.common.equipment.base_rf import base_rf_equipment as base_rf_equip
from cte_test.common.equipment.base_rf import error as base_rf_equip_error
from cte_test.common.lib.toolkit.rf import defines as rf_def
from cte_test.common.lib.toolkit.rf.lte import defines as lte_def
from cte_test.common.test_phases.universal import decorators
from cte_test.rf.test_phases import cellular
from station_build_lib.parser import lte_arg_parser
# from cte_test.rf.test_phases.cellular.args import lte_arg_parser
from cte_test.rf.test_phases.cellular.tests import rf_test
from cte_test.rf.test_phases.cellular.tests import lte
from cte_test.rf.test_phases.cellular.utils import rf_path_map
from station_build_lib import rf_builder
from station_run_lib.rf_base import RfBase
from mars.input import test_planner_util
import time

class Lte(lte.Lte):
  """LTE test functions."""

  def __init__(self):
    pass
  
  @decorators.pre_post_test_phase_tasks(
      cleanup_func=rf_test.error_cleanup, except_on_error=False
  )
  def gts_verify(self, test_data, method_params) -> Dict[str, str]:
    """LTE RF GTS Verify test phase.

        Args:
          test_data:  Data for running this test phase.
          method_params:  Parameters for this test phase function.

        Returns:
          Dictionary of the measurement results where key is the measurement name
          and the value is the measurement result.
    """
    test_data.logger.info(f'Running phase:{test_data.phase_name}')
    test_data.logger.info(f'test Lte.gts_verify:{test_data.dut_index}')

    rf_equip = test_data.state.get('rf_equip', None)
    dut = test_data.state.get('dut', None)
    args = lte_arg_parser.LteVerifyArgs(
        args=method_params,
        rf_channel_map=rf_builder.RF_CHANNELS_MAP,
        test_data=test_data
    )

    # DUT config
    # args.tx_rf_paths = "TX_MAIN"
    dut_config_process_info = None
    if args.rx_sync == rf_def.RxSync.YES.value:
      if args.rx_waveform == 'ARB':
        dut_config_process_info = self.dut_config(dut=dut, args=args, is_async=True)
      elif args.rx_waveform == 'CW':
        # need to know what to do here
        dut_config_process_info = self.dut_config(dut=dut, args=args, is_async=True)
      else:
        raise ValueError('Error, rx_waveform can be ARB or CW only.')
    elif args.rx_sync == rf_def.RxSync.NO.value:
      dut_config_process_info = self.dut_config(dut=dut, args=args, is_async=False)
    
    # # Assign station RF path loss values in RF equipment if station RF path scheme has changed
    # self.instrument_assign_rf_path_loss(
    #     test_data=test_data, technology=rf_def.Technology.LTE,
    #     station_rf_path_scheme=args.station_rf_path_scheme, force_assign=False
    # )

    # # Configure RF SCU path if defined -- for Antenna switch
    # self.rf_scu_config(test_data=test_data, args=args)

    # RF analyzer config
    # if args.is_tx_being_measured and rf_equip:
    #   self.rf_analyzer_config(test_data=test_data, rf_equip=rf_equip, args=args)
    rf_connector_map_query_kwargs = {
      'technology': args.technology.name,
      'band': args.band_name,
      'channel': args.channel_range.value,
    }
    if args.is_tx_being_measured and rf_equip:
      RfBase.gprf_analyzer_config(
        # test_data=test_data,
        rf_equip=rf_equip,
        args=args,
        rf_connector_map_query_kwargs=rf_connector_map_query_kwargs
      )

    # Wait for the DUT config process to complete
    if dut_config_process_info:
      dut.rf.lte.config_stop(process_info=dut_config_process_info)

    # If Rx sync was run, then re-config RF generator power for measurement
    if args.rx_sync == rf_def.RxSync.YES.value and rf_equip:
      rf_equip.gprf.rfgen.set_power(power_dbm=args.rx_power_dbm)

    # Do any delay before measurement if specified
    if args.delay_ms_before_meas > 0:
      test_data.logger.info(
          'Waiting defined %s msec before running measurements...',
          args.delay_ms_before_meas
      )
      time.sleep(float(args.delay_ms_before_meas) / 1000)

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

    # Turn off RF signal generator if running in RF mode and RF sig gen is on
    if (
        args.testing_mode == 'RF_MODE'
        and args.is_rx_config_required and rf_equip
    ):
      rf_equip.gprf.rfgen.turn_off()
      rf_equip.gprf.config(except_on_error=True)

    rf_equip.lte.teardown()
    dut.rf.lte.teardown()

    return results