"""base class of measurement function implementation for cwm100."""
import csv
import os
import threading
import time
import timeit
from typing import Union
from cte_test.common.equipment.base_equipment import scpi_reading_to_float
from cte_test.common.equipment.base_rf import error as rf_error
from cte_test.common.equipment.rf.rns.cmw100.measure import MeasureFunction
from cte_test.common.equipment.rf.rns.define import ReliabilityIndicator
from station_drivers.cmp180.define import RfPort

class Measure:
  """CMW100 basic measure function"""

  def __init__(self, base, tech_cmd):
    self._base = base
    self._tech_cmd = tech_cmd
    self._measure_function = MeasureFunction.MEV
    self._measurements_enabled = []
    self._expected_level = 28
    self._meas_user_margin = 10
    self._is_list_mode_on: bool = False
    self._is_list_mode_debug_on: bool = False
    self._list_mode_step_args = None
    self._list_mode_expected_time = 0
    self._list_mode_overall_error = None
    self._list_mode_step_errors = None
    self._list_mode_expected_time = 0
    self._measurement_started_event = threading.Event()

  @property
  def logger(self):
    return self._base.logger

  @property
  def base(self):
    return self._base

  @property
  def is_list_mode_on(self):
    return self._is_list_mode_on

  @is_list_mode_on.setter
  def is_list_mode_on(self, value: bool):
    self._is_list_mode_on = value

  @property
  def is_list_mode_debug_on(self):
    return self._is_list_mode_debug_on

  @is_list_mode_debug_on.setter
  def is_list_mode_debug_on(self, value: bool):
    self._is_list_mode_debug_on = value

  @property
  def list_mode_step_args(self):
    return self._list_mode_step_args

  @list_mode_step_args.setter
  def list_mode_step_args(self, value: bool):
    self._list_mode_step_args = value

  @property
  def list_mode_expected_time(self):
    return self._list_mode_expected_time

  @list_mode_expected_time.setter
  def list_mode_expected_time(self, value: int):
    self._list_mode_expected_time = value

  @property
  def ignore_sync_error(self):
    """Flag to ignore reliability sync errors.

    Should only ignore sync errors if only measuring power and measuring at
    minimum power.
    """
    return bool(
      len(self._measurements_enabled) == 1
      and str(self._measurements_enabled[0]) == 'POWER'
      and self._expected_level < -45
    )

  def clear_list_mode_errors(self):
    """Clear list mode measurement errors."""
    self._list_mode_overall_error = None
    self._list_mode_step_errors = None

  def start_measurement(self) -> None:
    """starts or restarts the measurement on VSA."""
    command = f'INIT:{self._tech_cmd}:MEAS:{self._measure_function.name}'
    self.base.scpi_manager.send(command)
    self.base.scpi_manager.query('*OPC?')
    self._measurement_started_event.set()

  def wait_for_meas_start(self, timeout=10):
    """Wait for the measurement to start by checking meas start event.

    Args:
      timeout:  Timeout in seconds to wait for measurement to start.  If timeout
        is reached before the measurement starts, exception is raised.

    Raises:
      IOError:  Timeout is reached before measurement starts.
    """
    meas_start_state = self._measurement_started_event.wait(timeout=timeout)
    self._measurement_started_event.clear()
    if not meas_start_state:
      raise IOError(
        f'Timed out waiting for {self._tech_cmd} measurement to start.'
      )
    return meas_start_state

  def _add_scpi(self, command: str = '', add_opc: bool = False) -> None:
    """add the scpi command to scpi command manager.

    Args:
      command: scpi command to be sent to equipment.
      add_opc: if you need to add opc command.
    """
    self.base.scpi_manager.add_command(command=command, add_opc=add_opc)

  def set_rf_port(self, rf_port: Union[RfPort, str]) -> None:
    """Set the RF signal analyzer (test set Rx) input connector to use.

    Args:
      rf_port:  RF port in CMW100 to use for the RF signal analyzer input.
    """
    if isinstance(rf_port, str):
      rf_port = RfPort(rf_port)
    command = f"ROUTe:{self._tech_cmd}:MEAS:SPATh '{rf_port.value}';*OPC?"
    self._add_scpi(command)

  def set_expected_power(
      self, power_dbm: float, user_margin: Union[float, None] = None
  ) -> None:
    """configure the VSA expected power and user margin.

    Args:
      power_dbm: power expected to be measured on RF analyzer.
      user_margin: margin in dB to expected power.
    """
    self._add_scpi(f'CONF:{self._tech_cmd}:MEAS:RFS:ENP {power_dbm}')
    if user_margin:
      self.set_expected_power_user_margin(user_margin)
    self._expected_level = power_dbm

  def set_expected_power_user_margin(self, user_margin: float) -> None:
    """configure the VSA user margin for expected power.

    Args:
      user_margin: margin in dB to expected power.
    """
    self._add_scpi(f'CONF:{self._tech_cmd}:MEAS:RFS:UMAR {user_margin}')
    self._meas_user_margin = user_margin

  def _fetch_measurement(
      self,
      fetch_command,
      retry_count: int = 0,
      adjust_on_sync_error: bool = False,
      ignore_sync_error: bool = False,
      adjust_on_trigger_error: bool = False,
      except_on_error: bool = True,
  ):
    """Fetch measurement result by scpi command.

    Args:
      fetch_command: SCPI command.
      retry_count: number of retries.
      adjust_on_sync_error: Set to True to adjust expected power when sync error
        occurs.
      ignore_sync_error:  Set to True to ignore sync error.  This should only
        be used when measuring minimum power near the noise floor since CMW
        will have difficult time to find frame/slot boundaries at this level
        but still can report accurate power.
      adjust_on_trigger_error: Set to True to adjust expected power when trigger
        error occurs.
      except_on_error: Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      Measurement results.
    """
    fetch_result = self.base.scpi_manager.query(fetch_command)
    measurement = fetch_result.split(',')
    reliability = ReliabilityIndicator(int(measurement[0]))
    if reliability != ReliabilityIndicator.OK and not self.is_list_mode_on:
      if reliability == ReliabilityIndicator.SYNC_ERROR and ignore_sync_error:
        return measurement
      self.logger.error(
        'Measurement error due to returned reliability '
        f'of {reliability.name} which is reliability '
        f'value of {reliability.value}.'
      )
      if retry_count > 0:
        power_step = self.base.power_auto_range.power_step
        retry_active = True
        if reliability == ReliabilityIndicator.OVER_DRIVEN:
          self.set_expected_power(
            power_dbm=self._expected_level + power_step,
            user_margin=self._meas_user_margin,
          )
        elif reliability == ReliabilityIndicator.UNDER_DRIVEN:
          self.set_expected_power(
            power_dbm=self._expected_level - power_step,
            user_margin=self._meas_user_margin,
          )
        elif reliability == ReliabilityIndicator.TRIGGER_TIMEOUT:
          if adjust_on_trigger_error:
            self.set_expected_power(
              power_dbm=self._expected_level - power_step,
              user_margin=self._meas_user_margin,
            )
          else:
            retry_active = False
        elif reliability in [
          ReliabilityIndicator.SYNC_ERROR,
          ReliabilityIndicator.ACQUISITION_ERROR,
        ]:
          if adjust_on_sync_error:
            self.set_expected_power(
              power_dbm=self._expected_level - power_step,
              user_margin=self._meas_user_margin,
            )
          else:
            retry_active = False
        else:
          retry_active = False
        if retry_active:
          self.logger.info(f'Measure Retry {retry_count}')
          # execute to set expected power
          self.base.scpi_manager.run()
          self.stop_measurement()
          self.start_measurement()
          measurement = self._fetch_measurement(
            fetch_command=fetch_command,
            retry_count=retry_count - 1,
            adjust_on_sync_error=adjust_on_sync_error,
            ignore_sync_error=ignore_sync_error,
            adjust_on_trigger_error=adjust_on_trigger_error,
            except_on_error=except_on_error,
          )
        else:
          self.check_signal_reliability(
            reliability=reliability, except_on_error=except_on_error
          )
      else:
        # Exhausted all retries and still has reliability error; so fail here
        self.check_signal_reliability(
          reliability=reliability, except_on_error=except_on_error
        )

    return measurement

  def check_signal_reliability(
      self,
      reliability: ReliabilityIndicator,
      list_mode_step_index: Union[int, None] = None,
      except_on_error: bool = False
  ):
    """Check the signal reliability value returned from the equipment to ensure

    the signal reliability is good for the measurement; if not, raise exception.

    Args:
      reliability:  Reliability indicator value to check.
      list_mode_step_index:  If reliability value is from a list mode
        measurement, this is the step index of the list mode measurement that is
        associated with the reliablity value.  Set to None or omit if not using.
      except_on_error:  Set to True to raise exception on reliability error. Set
        to False to return exception object on reliability error.
    Return: Reliability error exception object if an error occurred and
      raise_exception_on_err = False; otherwise, None if no error occurred.

    Raises:
      MeasurementError:  Any signal reliability error if except_on_error = True.
    """
    if reliability == ReliabilityIndicator.OK:
      # Signal reliability is good for measurement
      error = None
    elif reliability == ReliabilityIndicator.OVER_DRIVEN:
      error = rf_error.MeasurementOverRangeError(
        list_mode_step_index=list_mode_step_index
      )
    elif reliability == ReliabilityIndicator.UNDER_DRIVEN:
      error = rf_error.MeasurementUnderRangeError(
        list_mode_step_index=list_mode_step_index
      )
    elif reliability == ReliabilityIndicator.TRIGGER_TIMEOUT:
      error = rf_error.MeasurementTriggerTimeoutError(
        list_mode_step_index=list_mode_step_index
      )
    elif reliability == ReliabilityIndicator.SYNC_ERROR:
      error = rf_error.MeasurementSyncError(
        list_mode_step_index=list_mode_step_index
      )
    elif reliability == ReliabilityIndicator.ACQUISITION_ERROR:
      error = rf_error.MeasurementAcquisitionError(
        list_mode_step_index=list_mode_step_index
      )
    elif reliability == ReliabilityIndicator.MEASUREMENT_TIMEOUT:
      error = rf_error.MeasurementTimeoutError(
        list_mode_step_index=list_mode_step_index
      )
    elif reliability == ReliabilityIndicator.UNIDENTIFIED_ERROR:
      error = rf_error.MeasurementUnidentifiedError(
        list_mode_step_index=list_mode_step_index
      )
    elif reliability == ReliabilityIndicator.INVALID_MEASUREMENT:
      error = rf_error.MeasurementInvalidError(
        list_mode_step_index=list_mode_step_index
      )
    else:
      error = rf_error.MeasurementReliabilityError(
        reliability.name, reliability.value,
        list_mode_step_index=list_mode_step_index
      )

    if except_on_error and error:
      raise error
    return error

  def _parse_list_mode_results(
      self,
      step_index: int,
      meas_name: str,
      lm_results: dict,
      lm_results_cmds: dict,
      step_errors: list,
  ):
    """Parse list mode results for a given measurement.

    Args:
      step_index:  List mode step index.
      meas_name:  Measurement name to parse such as power_dbm.
      lm_results:  Cached list mode results; used to not have to re-query for
        results for each step index.
      lm_results_cmds:  Dictionary of the list mode commands that fetch results
        where key is the measurement name such as power_dbm and value is the
        command to use to get the results for the meas_name.
      step_errors:  List of step errors which will be inserted into the
        lm_results if step errors exist.  Set to None if no step errors, or you
        can still supply a list but have None for each step index item.

    Returns:
      Parsed result for the specified list mode step index.
    """
    meas_values = lm_results.get(meas_name, None)
    if meas_values is None:
      meas_cmd = lm_results_cmds[meas_name]
      resp = self.base.scpi_manager.query(meas_cmd)
      meas_values = resp.split(',')
      lm_results[meas_name] = meas_values
    total_meas_values = len(meas_values) - 1
    if step_index < total_meas_values:
      if step_errors and step_errors[step_index]:
        meas_value = step_errors[step_index]
      else:
        meas_value = scpi_reading_to_float(meas_values[step_index + 1])
        if meas_value == 'INV':
          meas_value = rf_error.MeasurementInvalidError(step_index)
        if meas_value == 'NCAP':
          meas_value = rf_error.MeasurementNotCapturedError(step_index)
    else:
      meas_value = ValueError(
        f'Cannot parse list mode result for measurement {meas_name} at step'
        f' index {step_index} because number of returned results is'
        f' {total_meas_values}'
      )
    return meas_value

  def wait_for_meas_completion(self, timeout, cmd=None) -> None:
    """Wait for the multi-evaluation measurement to complete.

    Args:
      timeout:  Timeout in msec.  If measurement is not done within this timeout
        value, an exception is raised.
      cmd:  Command to query the measurement state.  Set to None to use
        self._tech_cmd.

    Raises:
      RfEquipError:  Measurement did not complete within the specified timeout.
    """
    if cmd is None:
      cmd = f'FETC:{self._tech_cmd}:MEAS:MEV:STAT?'
    elapsed_time = -1
    start_time = timeit.default_timer()
    is_meas_done = False
    while not is_meas_done and (timeout is None or elapsed_time < timeout):
      meas_status = self.base.scpi_manager.query(cmd)
      elapsed_time = (timeit.default_timer() - start_time) * 1000
      if meas_status == 'RDY' or self._base.is_virtual_mode:
        is_meas_done = True
      else:
        time.sleep(0.025)
    if not is_meas_done:
      raise rf_error.MeasurementTimeoutError()

  def _function_to_cmd(self, function: MeasureFunction) -> str:
    """Convert modulation parameter to SCPI command field

    Args:
      function: CMW100 measurement function.

    Returns:
      Modulation field value for SCPI command.
    """
    if function == MeasureFunction.POW:
      cmd_func = 'POWer'
    elif function == MeasureFunction.SPEC:
      cmd_func = 'SPECtrum'
    elif function == MeasureFunction.FFTS:
      cmd_func = 'FFTSanalyzer'
    elif function == MeasureFunction.IQVS:
      cmd_func = 'IQVSlot'
    elif function == MeasureFunction.EPS:
      cmd_func = 'EPSensor'
    elif function == MeasureFunction.IQR:
      cmd_func = 'IQRecorder'
    elif function == MeasureFunction.PLOS:
      cmd_func = 'PLOSs'
    elif function == MeasureFunction.MEV:
      cmd_func = 'MEV'
    else:
      raise ValueError(
        '_modulation_to_cmd error:  Measurement function '
        f'{function.name} not supported.'
      )
    return cmd_func

  def stop_measurement(self) -> None:
    """Force stop a measurement that is running.

    Any measurement stop error will be handled here since force stopping a
    measurement is usually done due to some other error; so any measurement stop
    errors will be caught here so that the original error is NOT masked.

    Raises:
      IO Error if command failed.
    """
    abort_cmd = (
      f'ABOR:{self._tech_cmd}:'
      f'MEAS:{self._function_to_cmd(self._measure_function)};*OPC?'
    )
    abort_status = self.base.scpi_manager.query(abort_cmd)
    if abort_status != '1':
      raise IOError(f"Command '{abort_cmd}' failed.")

  def check_error(self):
    """Check for any error in this equipment RF module.

    Returns:
      None if no error.  Otherwise, if there is an error then returns a string
      describing the error.  If there is a list mode measurement error,
      then will return a dictionary where the key is the list mode measurement
      step index that the error occurred at and the value contains an error
      exception object or error message for that associated step.
    """
    if self._list_mode_overall_error:
      error = self._list_mode_overall_error, self._list_mode_step_errors
      self.clear_list_mode_errors()
      return error
    return self._base.check_error()

  def _list_mode_error_check(self, command, readings=None):
    """Check for reliability errors in each step of last list mode measurement.

    Args:
    command:  Command to retrieve list mode status for each step.
    readings:  List mode measurement readings.  Used to insert RfEquipError
      exception objects in steps that have errors.  Set to None if not using and
      instead using the returned list of step_errors to insert errors in the
      results during post-process.

    Warnings:
      readings may be altered if step errors are detected.  These step errors
      will be inserted in associated step readings.

      This function will NOT raise an exception if errors occurred.  It's up to
      the calling function to determine if should raise an exception.

    Returns:
      Tuple of (overall_error, step_errors):
        overall_error:  RfEquipError exception object of the overall error that
          occurred for the list mode measurement.
        step_errors:  List of step errors.  If a step does not have an error,
            the value will be None.  If there is an error, the value will
            contain an exception object describing the error such as over-range.

        List mode error return value example:
          (
              MeasurementOverRangeError,
              [
                  None,
                  MeasurementOverRangeError,
                  None,
                  MeasurementUnderRangeError,
                  MeasurementTriggerTimeoutError,
              ]
          )

      If no error occurred, then returns (None, None)
    """
    overall_error = None
    response = self.base.scpi_manager.query(command)
    fields = response.split(',')
    # Check the overall reliability error first
    reliability = ReliabilityIndicator(int(fields[0]))
    overall_error = self.check_signal_reliability(
      reliability, except_on_error=False
    )
    if not overall_error:
      return None, None

    self.logger.error('List mode measurement overall error: %s', overall_error)

    step_errors = []
    for step_index in range(0, len(fields) - 1):
      step_rel_value = fields[step_index + 1]
      if step_rel_value == 'INV':
        step_rel_value = 9999
      reliability = ReliabilityIndicator(int(step_rel_value))
      step_error = self.check_signal_reliability(
        reliability=reliability, list_mode_step_index=step_index,
        except_on_error=False
      )
      if (
          step_error
          and isinstance(step_error, rf_error.MeasurementInvalidError)
          and isinstance(overall_error, rf_error.MeasurementTriggerTimeoutError)
      ):
        # If step error is measurement invalid ("INV"), then check the overall
        # error for trigger timeout because trigger timeout will put "INV"
        # in each step's reliability field
        step_error = rf_error.MeasurementTriggerTimeoutError(step_index)
      step_errors.append(step_error)
      if step_error:
        self.logger.error('List mode measurement error: %s', step_error)
        if readings is not None:
          readings[step_index] = step_error
        # If found error in one of the step reliability values but overall
        # error is None, then make sure to set overall error; this condition
        # should never occur
        if overall_error is None:
          overall_error = step_error

    return overall_error, step_errors

  @classmethod
  def _list_mode_build_expected_powers(cls, step_args):
    """Build expected powers used in list mode measurements.

    This will add the crest factor (user margin) if defined to the final
    expected power since list mode does not use a separate user margin setting.

    Args:
      step_args:  List mode step arguments dictionary.

    Returns:
      List of expected powers in dBm for each step in the list mode measurement.
    """
    exp_pwrs = []
    total_steps = len(step_args['tx_power_dbm'])
    for step_index in range(0, total_steps):
      exp_pwr = step_args['tx_expected_power_dbm'][step_index]
      # If tx_expected_power_dbm argument not defined, then use the tx_power_dbm
      # argument which is the power level set in the DUT
      if isinstance(exp_pwr, str) and len(exp_pwr) == 0:
        exp_pwr = step_args['tx_power_dbm'][step_index]
        try:
          exp_pwr = float(exp_pwr)
        except ValueError as error:
          raise ValueError(
            f'List mode step#{step_index} config error: tx_expected_power_dbm'
            f' is not specified so have to use the argument tx_power_dbm'
            f' value instead for Tx expected power setting, but this value of'
            f' {exp_pwr} is not a numeric value.  As a result, you must add a'
            f' numeric value to the argument tx_expected_power_dbm in order'
            f' to set a valid value for Tx expected power.'
          ) from error
      else:
        try:
          exp_pwr = float(exp_pwr)
        except ValueError as error:
          raise ValueError(
            f'List mode step#{step_index} config error:'
            f'  tx_expected_power_dbm must be a numeric value.'
          ) from error
      # Add the crest factor to the final expected power value if its defined
      crest_factor = step_args['tx_crest_factor_db'][step_index]
      if isinstance(crest_factor, (int, float)) or len(crest_factor) > 0:
        try:
          exp_pwr = exp_pwr + float(crest_factor)
        except ValueError as error:
          raise ValueError(
            f'List mode step#{step_index} config error:  tx_crest_factor_db'
            f' must be a numeric value.'
          ) from error
      exp_pwrs.append(exp_pwr)
    return exp_pwrs

  def teardown(self) -> None:
    """Perform any clean-up tasks for the most recent task that was executed."""
    self.is_list_mode_on = False
    self.base.scst_manager.teardown()


def list_mode_load_args(file_path):
  """Load arguments from CSV file for running list mode.

  Args:
    file_path:  CSV file path of list mode arguments.
  """
  args = {}
  if not os.path.exists(file_path):
    raise FileNotFoundError(
      f'list_mode_load_args error:  Cannot find list mode arguments file path'
      f' \'{file_path}\'.'
    )
  with open(file_path, encoding='utf-8') as csv_file:
    csv_reader = csv.DictReader(csv_file)
    for row in csv_reader:
      for param_name, param_val in row.items():
        if param_name not in args:
          args[param_name] = []
        # If comma exists in the param value, then this is a list type
        if ',' in param_val:
          param_val = param_val.split(',')
          if len(param_val) > 1 and len(param_val[-1]) == 0:
            # Trailing comma exists; so remove last item since it is blank
            param_val = param_val[:-1]
        elif param_val.lower() == 'false':
          param_val = False
        elif param_val.lower() == 'true':
          param_val = True
        args[param_name].append(param_val)
  return args
