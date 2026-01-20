"""CMP180 GPRF module"""
import logging
from typing import List
from typing import Union
from cte_test.common.equipment.base_rf.base_rf_module import RfProcessStartInfo
from cte_test.common.equipment.base_rf.error import SystemConfigError
from cte_test.common.equipment.base_rf.gprf import BaseGprf
from cte_test.common.equipment.base_rf.gprf import defines as gprf_def
from cte_test.common.lib.toolkit.rf import defines as rf
from station_drivers.cmp180.measure import list_mode_load_args
from station_drivers.cmp180.measure_gprf import MeasureGprf
from station_drivers.cmp180.signal_generator import SignalGenerator


class Gprf(BaseGprf):
  """class of CMP180 GPRF function"""

  def __init__(
      self,
      equip,
      log_to_file: Union[str, None] = None,
      log_to_console: bool = False,
      min_log_level: int = logging.INFO,
  ):
    """Create and initialize equipment CMP180 GPRF module object.

    Args:
      equip:  CMP180 base equipment object.
      log_to_file:  Log file path to send log messages to.  Set to None to
        disable logging to a file.  Set to 'default', to log to default file
        path which will be put in same directory path as the parent
        equip. logger
        and the file name will be equip-rf-<tech>.log.
      log_to_console:  Set to True to enable logging to console window.
      min_log_level:  Minimum log level for a log message to send to the log
        handlers of the log channel.  Any log message at a log level below this
        will be ignored.
    """
    super().__init__(
      equip=equip,
      log_to_file=log_to_file,
      log_to_console=log_to_console,
      min_log_level=min_log_level,
    )
    self._create_resources()

  def _create_resources(self) -> None:
    """create rf signal generator and analyzer resources."""
    self.logger.info('Create rfgen and rfanz in CMP180')
    self._rfgen = SignalGenerator(equip=self.equip)
    self._rfanz = MeasureGprf(equip=self.equip)

  def init(self) -> None:
    """Performs any required initialization before the measurement function is

    used.
    """

    # initialize RF signal generator.
    self.rfgen.init()

    # initialize RF analyzer.
    self.rfanz.init()

  def teardown(self) -> None:
    """Perform any clean-up tasks for the most recent task that was executed."""
    self.rfgen.teardown()
    self.rfanz.teardown()
    self.equip.scst_manager.teardown()

  def _config_worker(self, config_info: RfProcessStartInfo):
    """Configure the equip specific technology module using the queued API
    calls.

    This is the worker thread function for configuring the equip specific
    technology module.

    Args:
      config_info:  Information about how to perform the configuration process.

    Raises:
      IOError:  Communication I/O error.
      NotImplementedError
    """
    except_on_error = config_info.args.get('except_on_error', True)
    self.equip.scpi_manager.run()
    if except_on_error:
      sys_error_message = self.equip.check_error()
      if sys_error_message:
        raise SystemConfigError(sys_error_message)

  def _measure_worker(self, measure_info: RfProcessStartInfo):
    """Perform measurements in the equip for a specific technology module.

    This is the worker thread function for performing measurements in the equip
    for a specific technology module.

    Args:
      measure_info:  Information about how to perform the measurement process.

    Returns:
      Results: Measurement Results.
    Raises:
      Reliability Error:  Reliability Indicator Error.
    """
    except_on_error = measure_info.args.get('except_on_error', True)

    # Set the total measurement cycles to run (statistical count) if specified
    if 'tx_meas_cycles' in measure_info.args:
      total_cycles = measure_info.args['tx_meas_cycles']
      statistics_count = gprf_def.TxMeasureStatisticCount(
        power=5, spectrum=total_cycles, fft_analyzer=total_cycles,
        iq_vs_slot=total_cycles, ep_sensor=total_cycles
      )
      self._rfanz.set_tx_measurement_statistic_count(statistics_count)

    self.rfanz.start_measurement()
    return self.fetch(except_on_error)

  def wait_for_ready(self, **kwargs) -> bool:
    """Wait RF equipment is ready for DUT transmitting or receiving

    It usually waits for acquiring resource lock

    Args:
      How and what resource to wait.  Arguments will vary depending on the
      resource type.

    Return: Bool value: True - equipment ready, False - not ready

    Raises:
      CmdError: command error
    """
    wait_item = kwargs.get('item', 'equipment')

    if wait_item == 'measurement_start':
      timeout = kwargs.get('timeout', 10)
      return self.rfanz.wait_for_meas_start(timeout)

    return self.equip.wait_for_ready(**kwargs)

  def fetch(self, except_on_error: bool = True) -> dict:
    """fetch the measurement results from GPRF RF analyzer.

    Returns:
      All GPRF measurement results fetched from equipment.

    Raises:
      Value Error:  unknown measurement type error.
      Reliability Error: Reliability Indicator Error.
    """
    return self.rfanz.fetch(except_on_error=except_on_error)

  def enable_measurements(self, category: List[rf.TxMeasurementType]) -> None:
    """enable measurement by categories

    Args:
      category: measurements to be enabled.
    """
    self.rfanz.enable_measurements(category)

  def set_tx_frequency(self, frequency_hz: int) -> None:
    """configure testing tx(vsa) frequency unit Hz.

    Args:
      frequency_hz: uplink frequency in Hz for RF analyzer.
    """
    self.rfanz.set_frequency(frequency_hz=frequency_hz)

  def set_rx_frequency(self, frequency_hz: int):
    """configure testing rx(vsg) frequency unit Hz.

    Args:
      frequency_hz: downlink frequency in Hz for RF signal generator.
    """
    self.rfgen.set_frequency(frequency_hz=frequency_hz)

  def set_rx_power_level(self, power_dbm: Union[float, int]):
    """configure device expected receiving power by adjusting vsg output
    power"""
    self.rfgen.set_power(power_dbm=power_dbm)

  def set_waveform(self, is_cw: bool, waveform_file: str = ''):
    """set playing waveform file or cw tone"""
    self.rfgen.set_waveform(is_cw=is_cw, waveform_file=waveform_file)

  def set_tx_expected_power(
      self, power_dbm: float, user_margin: Union[float, None] = None
  ):
    """configure expected transmitted power from device.

    Args:
      power_dbm: input power of CMP180 expect
      user_margin: margin power to expected power.
    """
    self.rfanz.set_expected_power(power_dbm=power_dbm, user_margin=user_margin)

  def set_trigger_timeout(self, timeout_s: Union[float, int]) -> None:
    """configure VSA trigger timeout, unit: seconds.

    Args:
      timeout_s: trigger timeout in second.
    """
    # Set trigger timeout in seconds
    self.rfanz.set_trigger_timeout(timeout_s=timeout_s)

  def list_mode_config(
      self,
      step_args_file_path: Union[str, None] = None,
      step_args: Union[dict, None] = None,
      sync_rf_gen_rf_anz: bool = True,
      retrigger_on_freq: bool = True,
      timeout: Union[float, int] = 10.0,
  ):
    """Configure list mode steps.

    Args:
      step_args_file_path:  CSV file path to get list mode step arguments for
        RF signal generator and RF signal analyzer.  If step_args is defined,
        then argument values will be retrived from the step_args dictionary
        instead; so this file path will then be ignored.
      step_args:  Dictionary of the RF signal generator/analyzer list mode
        arguments for each step.  If this is defined, step_args_file_path
        is ignored.
      sync_rf_gen_rf_anz:  Set to True to run the RF signal generator and RF
        signal analyzer in sync if supported by the RF test equipment.
        Otherwise, if False, both the generator and analyzer will run each step
        based on the defined step length for each step, but both can be
        re-synchronized with trigger steps by setting retrigger_on_freq to True.
      retrigger_on_freq:  Set to True if the list mode will need to re-trigger
        on any frequency change.  The trigger event source will always be the
        DUT uplink signal to create a new RF rise event.
      timeout:  Timeout in seconds for each trigger step.
   """
    if step_args_file_path and not step_args:
      step_args = list_mode_load_args(step_args_file_path)

    # Config RF signal generator list mode if Rx arguments are present in the
    # step args dictionary; use rx_power_dbm argument to detect Rx arguments
    if 'rx_power_dbm' in step_args and step_args['rx_power_dbm'][0]:
      self.rfgen.list_mode_config(
        step_args=step_args,
        sync_rf_gen_rf_anz=sync_rf_gen_rf_anz,
        retrigger_on_freq=retrigger_on_freq,
        timeout=timeout,
      )

    # Config RF signal analyzer list mode if Tx arguments are present in the
    # step args dictionary; use tx_power_dbm argument to detect Tx arguments
    if 'tx_power_dbm' in step_args and step_args['tx_power_dbm'][0]:
      self.rfanz.list_mode_config(
        step_args=step_args,
        retrigger_on_freq=retrigger_on_freq,
        timeout=timeout,
      )

  def check_error(self):
    """Check for any error in this equipment RF module.

    Returns:
      None if no error.  Otherwise, if there is an error then returns a string
      describing the error.  If there is a list mode measurement error,
      then will return a dictionary where the key is the list mode measurement
      step index that the error occurred at and the value contains an error
      exception object or error message for that associated step.
    """
    return self._rfanz.check_error()
