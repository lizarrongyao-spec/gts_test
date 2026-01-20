"""station bits phases"""
from cte_test.common.communication.comm import CmdError
from cte_test.common.dut import android
from cte_test.common.test_phases import decorators
from cte_test.common.test_phases.android import StationBitsPhases as StationBitsPhasesBase
from mars.context import station
from mars.input import test_planner_util


class StationBitsPhases(StationBitsPhasesBase):
  """class to provide station bits phases"""

  def set_station_bits(self, test_data, method_params):
    """ set station bits and read back

    The function assumes dut object (created before hand) is available in the
    test_data.state

    Args:
      test_data:  A standard MARS data structure passed to all test functions

      method_params: A dictionary of name/value pairs through which variables
      are passed from Test Planner CSV files to the phase functions.
      Following describes any param names that are used in this function
        None

    Returns:
      results - A dictionary with the following keys
        status - True or False to indicate if this function succeeded or not
        final_result - result if DUT test status as reported by MARS
        connection_type - USB or WIFI
        connection_status - True or False

    Note:- make sure this test phase is configured to always run
    """

    del method_params  # Unused by set_station_bits.

    keys = ['status', 'final_result', 'connection_type', 'connection_status']
    results = dict.fromkeys(keys, None)

    dut = test_data.state['dut']

    # capture the connection_type USB or WIFI
    connection_type = str(dut.adb.connection_type.value)
    test_data.logger.debug('connection_type=%s', connection_type)
    if connection_type == 'TCPIP':
      results['connection_type'] = 'WIFI'
    else:
      results['connection_type'] = connection_type

    # Get Mars final result
    test_result = test_data.GetCurrentTestResult()

    final_result = None
    connection_status = False
    station_bits_status = False

    try:
      dut.set_station_bits(
          station_id=station.identity.station_name,
          test_status=test_result,
          test_mode=station.config.station_mode
      )
      station_bits_status = True
      connection_status = True
      final_result = test_result
    except CmdError:
      test_data.logger.exception('Failed to set station bits')
    except android.StationBitsError:
      test_data.logger.exception('Station bits did not write properly')

    # Log final result
    test_data.logger.debug('final_result=%s', test_result)

    # If station bits failed, then check connection status by reading sn
    try:
      if not connection_status and test_data.dut_sn == dut.get_sn():
        connection_status = True
    except CmdError:
      test_data.logger.exception('Failed to get dut sn')
    except android.SnMismatchError:
      test_data.logger.exception('The current SN does not match DUT SN!')

    # If the DUT is not connected, get the state via adb
    if not connection_status:
      dut_state = dut.adb.cmd('get-state', except_on_error=False).\
        stdout.strip()
      test_data.logger.error(
        f'DUT failed to get sn, dut state is {dut_state}'
      )

    results['connection_status'] = connection_status
    results['status'] = station_bits_status
    results['final_result'] = final_result

    return results

