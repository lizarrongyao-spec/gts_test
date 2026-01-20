"""Implementation of cwm100 GPRF measurement module."""

import copy
import enum
from typing import List
from typing import Union
from cte_test.common.equipment.base_equipment import ScpiCommandManager
from cte_test.common.equipment.base_equipment import scpi_reading_to_float
from cte_test.common.equipment.base_rf import error as rf_error
from cte_test.common.equipment.base_rf.gprf import TxMeasureStatisticCount
from cte_test.common.lib.toolkit.rf import defines as rf
from cte_test.common.equipment.rf.rns.cmw100.measure import MeasureFunction
from cte_test.common.equipment.rf.rns.define import ReliabilityIndicator
from station_drivers.cmp180.define import RfPort
from station_drivers.cmp180.measure import Measure

class MeasureGprf(Measure):
  """CMP180 GPRF measurement module"""

  _SOFTWARE_OPTION = {
    MeasureFunction.IQVS: "KM011",
    MeasureFunction.SPEC: "KM010",
    MeasureFunction.PLOS: "KM015",
  }

  def __init__(self, equip):
    """Create and initialize equipment CMP180 GPRF measure module object.

    Args:
      equip:  CMP180 base equipment object.
    """
    super().__init__(base=equip, tech_cmd="GPRF")
    self._measure_function = MeasureFunction.POW

  def init(self) -> None:
    """Performs any required initialization before the measurement function is

    used.
    """
    self.logger.info("Init GPRF Measurement module.")
    # reset GPRF module.
    self.reset()
    self.set_rf_port(RfPort.RF1_1)
    # clear the external attenuation.
    self.set_external_attenuation(attenuation=0)
    self.list_mode_disable()
    self.set_trigger_source(trigger_source="Free Run")
    self.set_trigger_slope(slope="REDG")
    self.set_trigger_mode(mode="ONCE")
    self.set_trigger_offset(offset=25 * 1e-6)
    self.set_step_length(length_us=1000)
    self.set_measurement_length(length_us=950)

    self.set_measurement_repetition(repetition="SINGleshot")
    if self._is_software_option_supported(MeasureFunction.SPEC):
      self.set_measurement_repetition(
        function=MeasureFunction.SPEC, repetition="SINGleshot"
      )
    self.set_measurement_repetition(
      function=MeasureFunction.FFTS, repetition="SINGleshot"
    )
    statistics_count = TxMeasureStatisticCount(
      power=10, spectrum=1, fft_analyzer=1, iq_vs_slot=20, ep_sensor=1
    )
    self.set_tx_measurement_statistic_count(statistics_count)

    self._add_scpi(add_opc=True)
    self.base.scpi_manager.run()
    sys_error_message = self.base.check_error()
    if sys_error_message:
      raise rf_error.SystemConfigError(sys_error_message)
    self.logger.info("Completed initializing GPRF measurement.")

  def reset(self) -> None:
    """Reset the GPRF measurement function"""
    self._add_scpi("SYST:RESET 'GPRF Meas';*OPC?")

  def set_external_attenuation(self, attenuation: float) -> None:
    """Set the external attenuation on GPRF measurement module.

    Args:
        attenuation: external attenuation power in dB.
    """
    self._add_scpi(f"CONFigure:GPRF:MEAS:RFSettings:EATTenuation {attenuation}")

  def set_trigger_timeout(
      self,
      timeout_s: Union[float, int],
      function: MeasureFunction = MeasureFunction.POW,
  ) -> None:
    """configure VSA trigger timeout, unit: seconds.

    Args:
      function: measure function type.
      timeout_s: trigger timeout in second.
    """
    # Set trigger timeout in seconds
    self._add_scpi(f"TRIG:GPRF:MEAS:{function.name}:TOUT {timeout_s}s")

  def set_trigger_source(
      self, trigger_source: str, function: MeasureFunction = MeasureFunction.POW
  ) -> None:
    """configure VSA trigger source.

    Args:
      function: measure function type.
      trigger_source: trigger source defined in CMP180.
    """
    self._add_scpi(f"TRIG:GPRF:MEAS:{function.name}:SOUR '{trigger_source}'")

  def set_trigger_slope(
      self, slope: str, function: MeasureFunction = MeasureFunction.POW
  ) -> None:
    """configure VSA trigger slope.

    Args:
      function: measure function type.
      slope: trigger slope defined in CMP180.
    """
    self._add_scpi(f"TRIG:GPRF:MEAS:{function.name}:SLOP {slope}")

  def set_trigger_threshold(
      self, threshold: float, function: MeasureFunction = MeasureFunction.POW
  ) -> None:
    """configure VSA trigger threshold in dB.

    Args:
      function: measure function type.
      threshold: trigger threshold defined in CMP180.
    """
    self._add_scpi(f"TRIG:GPRF:MEAS:{function.name}:THR {threshold}")

  def set_trigger_min_time_gap(
      self,
      min_time: Union[int, float],
      function: MeasureFunction = MeasureFunction.POW,
  ) -> None:
    """Configure VSA trigger minimum time gap in seconds.

    The trigger min time gap is the amount of time the power must be below the
    trigger threshold before going back over the trigger threshold to consider
    as a valid trigger event.

    Args:
      function: measure function type.
      min_time: Trigger min time gap in seconds.
    """
    self._add_scpi(f"TRIG:GPRF:MEAS:{function.name}:MGAP {min_time}")

  def set_trigger_offset(
      self, offset: float, function: MeasureFunction = MeasureFunction.POW
  ) -> None:
    """configure VSA trigger delay in second.

    Args:
      function: measure function type.
      offset: trigger offset defined in CMP180.
    """
    self._add_scpi(f"TRIG:GPRF:MEAS:{function.name}:OFFS {offset}")

  def set_trigger_mode(
      self, mode: str, function: MeasureFunction = MeasureFunction.POW
  ) -> None:
    """configure VSA trigger mode - once, sweep, all, preselect

    Args:
      function: measure function type.
      mode: trigger mode defined in CMP180.
    """
    self._add_scpi(f"TRIG:GPRF:MEAS:{function.name}:MODE {mode}")

  def set_measurement_length(
      self, length_us: float, function: MeasureFunction = MeasureFunction.POW
  ) -> None:
    """configure VSA trigger measurement length in second.

    Args:
      function: measure function type.
      length_us: measurement length defined in CMP180 in unit us.
    """
    self._add_scpi(f"CONFigure:GPRF:MEAS:{function.name}:MLEN {length_us}us")

  def set_step_length(
      self, length_us: float, function: MeasureFunction = MeasureFunction.POW
  ) -> None:
    """configure VSA trigger step length in second.

    Args:
      function: measure function type.
      length_us: step length defined in CMP180 in unit us.
    """
    self._add_scpi(f"CONFigure:GPRF:MEAS:{function.name}:SLEN {length_us}us")

  def set_measurement_repetition(
      self, repetition: str, function: MeasureFunction = MeasureFunction.POW
  ) -> None:
    """Configure the repetition to single or repeat of GPRF measurement

    Args:
      function: measure function type.
      repetition: measurement repetition defined in CMP180.
    """
    self._add_scpi(
      f"CONFigure:GPRF:MEAS:{self._function_to_cmd(function)}:"
      f"REPetition {repetition}"
    )

  def set_tx_measurement_statistic_count(
      self, statistic_count: TxMeasureStatisticCount
  ) -> None:
    """configure the measurement statistic count

    Args:
      statistic_count: measurement statistic counts.
    """
    self._add_scpi(f"CONFigure:GPRF:MEAS:POWer:SCOunt {statistic_count.power}")
    self._add_scpi(
      "CONFigure:GPRF:MEAS:FFTSanalyzer:SCOunt "
      f"{statistic_count.fft_analyzer}"
    )
    if self._is_software_option_supported(MeasureFunction.SPEC):
      self._add_scpi(
        "CONFigure:GPRF:MEASurement:SPECtrum:SCOunt "
        f"{statistic_count.spectrum}"
      )
    if self._is_software_option_supported(MeasureFunction.IQVS):
      self._add_scpi(
        "CONFigure:GPRF:MEASurement:IQVSlot:SCOunt "
        f"{statistic_count.spectrum}"
      )

  def set_frequency(self, frequency_hz: int) -> None:
    """configure the Uplink testing frequency in Hz.

    Args:
      frequency_hz: uplink frequency in Hz for RF analyzer.
    """
    self._add_scpi(f"CONF:GPRF:MEAS:RFS:FREQ {frequency_hz}")

  def set_filter_type(self, filter_type: str) -> None:
    """configure the Uplink testing frequency in Hz.

    Args:
      filter_type: BANDpass | GAUSs | WCDMa | CDMA | TDSCdma
    """
    self._add_scpi(f"CONFigure:GPRF:MEAS:POWer:FILTer:TYPE {filter_type}")

  def set_bandwidth(self,
                    bandwidth_mhz: Union[int, float, rf.Bandwidth]) -> None:
    """configure testing bandwidth.

    Args:
      bandwidth_mhz: bandwidth in MHz.
    """
    if not isinstance(bandwidth_mhz, rf.Bandwidth):
      bandwidth_mhz = rf.Bandwidth(int(bandwidth_mhz * 1e6))
    bandwidth_hz = int(bandwidth_mhz.value)
    self._add_scpi(
      f"CONFigure:GPRF:MEAS:POWer:FILTer:BANDpass:BWIDth {bandwidth_hz}"
    )
    # self._add_scpi(
    #     f'CONFigure:GPRF:MEAS:POWer:FILTer:GAUSs:BWIDth {bandwidth_hz}'
    # )

  def _is_software_option_supported(self, function: MeasureFunction) -> bool:
    """check if function supported according the software options installed.

    Args:
      function: CMP180 measurement function.

    Returns:
      True/False to indicate function supported or not.
    """
    if function in self._SOFTWARE_OPTION:
      option_required = self._SOFTWARE_OPTION[function]
      return option_required in self._base.software_options
    return True

  def enable_measurements(self, category: List[rf.TxMeasurementType]) -> None:
    """enable GPRF measurement by measurement categories

    Args:
      category: measurement required to be enabled.

    Raises:
      Value Error:  unknown measurement type error.
    """
    self.logger.info("Configuring the measurements of GPRF analyzer")
    self._measurements_enabled = category.copy()
    for measurement in category:
      if measurement == rf.TxMeasurementType.POWER:
        self._measure_function = MeasureFunction.POW
      elif measurement == rf.TxMeasurementType.SPECTRUM_ANALYZER:
        self._measure_function = MeasureFunction.SPEC
      elif measurement == rf.TxMeasurementType.FFT_SPECTRUM_ANALYZER:
        self._measure_function = MeasureFunction.FFTS
      else:
        raise ValueError(f"unknown measurement type {measurement}")

  def fetch(self, except_on_error: bool = True) -> dict:
    """Fetch GPRF measurement results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      All GPRF measurement results fetched from equipment.

    Raises:
      Value Error:  unknown measurement type error.
      Reliability Error: Reliability Indicator Error.
    """
    measurement_results = {}
    try:
      for measurement in self._measurements_enabled:
        if measurement == rf.TxMeasurementType.POWER:
          measurement_results[measurement] = self._power_measurement(
            except_on_error=except_on_error
          )
        elif measurement == rf.TxMeasurementType.SPECTRUM_ANALYZER:
          measurement_results[measurement] = self._spectrum_measurement(
            except_on_error=except_on_error
          )
        elif measurement == rf.TxMeasurementType.FFT_SPECTRUM_ANALYZER:
          measurement_results[measurement] = self._fft_measurement(
            except_on_error=except_on_error
          )
        else:
          raise ValueError(
            f"unsupported measurement type {self._measure_function.name}"
          )
    finally:
      self.stop_measurement()
      self._measurements_enabled.clear()
    return measurement_results

  def _power_measurement(self, except_on_error: bool = True) -> rf.PowerResults:
    """CMP180 gprf tx power measurement, fetch the tx power measurement

    results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      GPRF Power measurement result.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    avg_measure_results = self._fetch_measurement(
      fetch_command="FETC:GPRF:MEAS:POW:AVER?",
      retry_count=self.base.power_auto_range.retry_count,
      except_on_error=except_on_error,
    )
    peak_measure_results = self.base.scpi_manager.query(
      "FETC:GPRF:MEAS:POW:PEAK:MAX?"
    ).split(",")

    if self.is_list_mode_on:
      avg_power_list = [
        scpi_reading_to_float(avg_measure_results[i])
        for i in range(1, len(avg_measure_results))
      ]
      peak_power_list = [
        scpi_reading_to_float(peak_measure_results[i])
        for i in range(1, len(peak_measure_results))
      ]
      power_measure_results = rf.PowerResults(
        average_power_dbm=avg_power_list,
        peak_power_dbm=peak_power_list,
      )
      if self.is_list_mode_on:
        reliability = ReliabilityIndicator(int(avg_measure_results[0]))
        if reliability != ReliabilityIndicator.OK:
          overall_error, step_errors = self._list_mode_error_check(
            "CALC:GPRF:MEAS:POW:AVER?", avg_power_list
          )
          self._list_mode_overall_error = overall_error
          self._list_mode_step_errors = step_errors
          if overall_error and except_on_error:
            raise overall_error
    else:
      avg_power = avg_measure_results[1]
      peak_power = peak_measure_results[1]
      power_measure_results = rf.PowerResults(
        average_power_dbm=scpi_reading_to_float(avg_power),
        peak_power_dbm=scpi_reading_to_float(peak_power),
      )
    return power_measure_results

  def _spectrum_measurement(
      self, except_on_error: bool = True
  ) -> rf.SpectrumAnalyzerResults:
    """CMP180 max tx power measurement, fetch the max tx power measurement

    results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      GPRF Spectrum measurement result.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    measure_results = self._fetch_measurement(
      fetch_command=(
        "FETCh:GPRF:MEAS:SPECtrum:REFMarker:SPEak?  AUTopeak,CURRent"
      ),
      retry_count=self.base.power_auto_range.retry_count,
      except_on_error=except_on_error,
    )
    spec_measure_results = rf.SpectrumAnalyzerResults(
      peak_frequency_hz=int(scpi_reading_to_float(measure_results[1])),
      peak_power_dbm=scpi_reading_to_float(measure_results[2]),
    )
    return spec_measure_results

  def _fft_measurement(
      self, except_on_error: bool = True
  ) -> rf.FftSpectrumAnalyzerResults:
    """Fetch the measurement result of FFTSA test

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      GPRF FFT Spectrum analyzer measurement result.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    measure_results = self._fetch_measurement(
      fetch_command="FETCh:GPRF:MEAS:FFTSanalyzer:PEAKs:AVERage?",
      retry_count=self.base.power_auto_range.retry_count,
      except_on_error=except_on_error,
    )
    fft_measure_results = rf.FftSpectrumAnalyzerResults(
      peak_search_frequency_hz=int(scpi_reading_to_float(measure_results[1])),
      peak_search_power_dbm=scpi_reading_to_float(measure_results[2]),
    )
    return fft_measure_results

  def list_mode_config(
      self,
      step_args: dict,
      retrigger_on_freq: bool,
      timeout: Union[float, int],
  ):
    """Configure list mode steps.

    Args:
      step_args:  Dictionary of the RF signal analyzer list mode arguments for
        each step.
      retrigger_on_freq:  Set to True if the list mode will need to re-trigger
        on any frequency change.  The trigger event source will always be the
        DUT uplink signal to create a new RF rise event.
      timeout:  Timeout in seconds for each trigger step.
    """
    self.logger.info("Configuring GPRF signal analyzer list mode...")

    self.clear_list_mode_errors()

    total_steps = len(step_args["step_length_us"])

    # Statistical count must be 1 for list mode
    self._add_scpi("CONFigure:GPRF:MEAS:POWer:SCOunt 1")
    # Set mode to be able to configure trigger for each step
    self._add_scpi("TRIGger:GPRF:MEAS:POWer:MODE PRESelect")
    # Set trigger source to IF Power
    self.set_trigger_source(trigger_source="IF Power")
    # Set trigger timeout
    self._add_scpi(f"TRIGger:GPRF:MEAS:POWer:TOUT {timeout}")
    # Set where the GPRF measurement trigger event is generated at
    # Can set to STEP or CENTered.  See CMW manual for details
    # We may need to adjust to use CENTered depending if RF signal generator
    # signal needs to be configured ahead of time before the next step
    self._add_scpi("CONFigure:GPRF:MEAS:POWer:LIST:TXITiming STEP")
    # Set list mode step range
    self._add_scpi("CONFigure:GPRF:MEAS:POWer:LIST:STARt 0")
    self._add_scpi(f"CONFigure:GPRF:MEAS:POWer:LIST:STOP {total_steps - 1}")
    # Set mode to be able to configure input RF port for each step
    self._add_scpi("CONFigure:GPRF:MEAS:POWer:LIST:CMWS:CMODe LIST")
    # Set mode to be able to configure power parameters for each step
    self._add_scpi("CONFigure:GPRF:MEAS:POWer:PSET LIST")

    # Set RF analyzer frequency in Hz for each step
    freqs_hz = []
    for step_index in range(0, total_steps):
      freq_mhz = step_args["tx_frequency_mhz"][step_index]
      if not freq_mhz:
        technology = step_args["technology"][step_index]
        freq_mhz = rf.get_carrier_center_frequency(
          technology=technology,
          channel=int(step_args["tx_channel"][step_index]),
          band=int(step_args["band"][step_index]),
          is_uplink=True,
        )
        step_args["tx_frequency_mhz"][step_index] = freq_mhz
      freq_hz = int(float(freq_mhz) * 1e6)
      freqs_hz.append(str(freq_hz))
    freq_list = ",".join(freqs_hz)
    self._add_scpi(f"CONFigure:GPRF:MEAS:POWer:LIST:FREQuency:ALL {freq_list}")

    # Set RF analyzer expected power level in dBm for all steps; add crest
    # factor if defined since list mode does not use global user margin setting
    exp_pwrs = self._list_mode_build_expected_powers(step_args)
    exp_pwr_list = ",".join([str(x) for x in exp_pwrs])
    self._add_scpi(f"CONFigure:GPRF:MEAS:POWer:LIST:ENPower:ALL {exp_pwr_list}")

    # Set RF port to use for all steps
    port_list = []
    for port in step_args["tx_rf_ports"]:
      if isinstance(port, enum.Enum):
        port = port.name
      port_list.append(port)
    port_list = ",".join(port_list)
    self._add_scpi(
      f"CONFigure:GPRF:MEAS:POWer:LIST:CMWS:CONNector:ALL {port_list}")

    # Create parameter sets for this list mode based on power settings required
    # for each step; a parameter set is assigned to each step
    param_set_idxs = self.create_list_mode_parameter_sets(step_args=step_args)

    # Set trigger for each step that requires it
    trigger_list = ["ON"]
    prev_freq = step_args["tx_frequency_mhz"][0]
    for step_index in range(1, total_steps):
      freq = step_args["tx_frequency_mhz"][step_index]
      if param_set_idxs[step_index] != param_set_idxs[step_index - 1]:
        trigger_list.append("ON")
      elif freq != prev_freq and retrigger_on_freq:
        trigger_list.append("ON")
      else:
        trigger_list.append("OFF")
      prev_freq = freq
    trigger_list = ",".join(trigger_list)
    self._add_scpi(
      f"CONFigure:GPRF:MEAS:POWer:LIST:RETRigger:ALL {trigger_list}")

    # Assign the parameter set to use for each step
    param_set_index_list = ",".join(param_set_idxs)
    self._add_scpi(
      f"CONFigure:GPRF:MEAS:POWer:LIST:PSET:ALL {param_set_index_list}"
    )

    # Turn on list mode
    self._add_scpi("CONFigure:GPRF:MEAS:POWer:LIST ON")
    self.is_list_mode_on = True
    self.list_mode_step_args = copy.deepcopy(step_args)

    # Enable power measurement
    self.enable_measurements([rf.TxMeasurementType.POWER])

    # Check for any config errors
    sys_error_message = self.base.check_error()
    if sys_error_message:
      raise rf_error.SystemConfigError(sys_error_message)

    self.logger.info(
      "Successfully completed configuring GPRF signal analyzer list mode."
    )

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

      This function will NOT raise an exception if errors occurred.  Its up to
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
    fields = response.split(",")
    # Check the overall reliability error first
    reliability = ReliabilityIndicator(int(fields[0]))
    overall_error = self.check_signal_reliability(
      reliability, except_on_error=False
    )
    if not overall_error:
      return None, None

    self.logger.error("List mode measurement overall error: %s", overall_error)

    if isinstance(
        overall_error,
        (rf_error.MeasurementOverRangeError,
         rf_error.MeasurementUnderRangeError),
    ):
      # Overall list mode error still could return readings for steps that did
      # not fail such as over-range; so process through the steps and replace
      # any step reading with an exception object if the step had reliability
      # error
      overall_error = None
      step_errors = []
      for step_index in range(0, len(fields) - 1):
        step_status = fields[step_index + 1]
        reading = None
        if readings:
          reading = readings[step_index]
        if step_status == "OK":
          step_error = None
        else:
          expected_power = float(
            self.base.scpi_manager.query(
              f"CONF:GPRF:MEAS:POW:LIST:ENP? {step_index}"
            )
          )
          if step_status == "OFL":
            step_error = rf_error.MeasurementOverRangeError(
              expected_power=expected_power,
              power_reading=reading,
              list_mode_step_index=step_index,
            )
          elif step_status == "INV":
            step_error = rf_error.MeasurementUnderRangeError(
              expected_power=expected_power,
              power_reading=reading,
              list_mode_step_index=step_index,
            )
          else:
            step_error = IOError(
              f"List mode measurement error:  Unknown step status of"
              f" {step_status} for step index {step_index}."
            )
        step_errors.append(step_error)
        if step_error:
          self.logger.error("List mode measurement error: %s", step_error)
          if readings and step_index < readings[step_index]:
            readings[step_index] = step_error
          if overall_error is None:
            overall_error = step_error
    else:
      step_errors = None

    return overall_error, step_errors

  def create_list_mode_parameter_sets(self, step_args: dict):
    """Create parameter set pool for a list mode measurement.

    Parameter sets contain settings for measuring power such as filter type,
    measurement window, step length, etc.  Each list mode step defines what
    parameter set to use from this parameter set pool.

    Args:
      step_args:  List mode step arguments dictionary.

    Returns:
      List of parameter set indexes to use for each list mode step.  This is
      needed for setting the trigger for each step since a re-trigger is
      required if the parameter set changes.
    """
    total_steps = len(step_args["technology"])
    step_param_set_indexes = []
    active_param_sets = []
    for step_index in range(0, total_steps):
      param_set = ListModeParameterSet(step_args, step_index)
      # Check if there already is a parameter set that was created in a previous
      # list mode step that is equal to this step parameter set; if so, use the
      # previous one to avoid duplicate parameter sets
      should_create_param_set = True
      for active_param_set_index in range(0, len(active_param_sets)):
        if param_set == active_param_sets[active_param_set_index]:
          should_create_param_set = False
          param_set = active_param_sets[active_param_set_index]
          break

      if should_create_param_set:  # This parameter set is new; so add
        param_set.index = len(active_param_sets)
        active_param_sets.append(param_set)
        param_set.to_scpi_cmds(equip=self.base)
      step_param_set_indexes.append(str(param_set.index))
    return step_param_set_indexes

  def list_mode_disable(self):
    """Disable list mode measurement."""
    self.is_list_mode_on = False
    self._add_scpi("CONF:GPRF:MEAS:POW:LIST OFF")

  def teardown(self) -> None:
    """Perform any clean-up tasks for the most recent task that was executed."""
    if self.is_list_mode_on:
      self.list_mode_disable()
    super().teardown()


class ListModeParameterSet:
  """Parameter set container of power measurement settings for
  GPRF list mode."""

  def __init__(
      self,
      step_args: dict,
      step_index: int,
  ):
    """Initialize the ParameterSet object.

    Args:
      step_args:  Dictionary of list mode step arguments.
      step_index:  List mode step index to create parameter set for.
    """
    self.index = None  # This parameter set index when used in list mode
    self.filter = None
    self.bandwidth = None  # MHz
    self.step_length = None  # usec
    self.measure_length = None  # usec
    self.measure_offset = None  # usec
    self.set(step_args=step_args, step_index=step_index)

  def __eq__(self, other):
    """Check if this power settings parameter set is equal to another one."""
    if self.filter != other.filter:
      return False
    if self.bandwidth != other.bandwidth:
      return False
    if self.step_length != other.step_length:
      return False
    if self.measure_length != other.measure_length:
      return False
    if self.measure_offset != other.measure_offset:
      return False
    return True

  def set(self, step_args: dict, step_index: int):
    """Set parameters based on a list mode step arguments.

    Args:
      step_args:  Dictionary of all steps in a list mode.
      step_index:  Step index to set parameters for.
    """
    if "tx_filter" in step_args and step_args["tx_filter"][step_index]:
      self.filter = step_args["tx_filter"][step_index]

    if (
        "tx_measure_bandwidth_mhz" in step_args
        and step_args["tx_measure_bandwidth_mhz"][step_index]
    ):
      self.bandwidth = int(
        float(step_args["tx_measure_bandwidth_mhz"][step_index]) * 1e6
      )

    if "step_length_us" in step_args and step_args["step_length_us"][
      step_index]:
      self.step_length = step_args["step_length_us"][step_index]

    if (
        "tx_measure_length_us" in step_args
        and step_args["tx_measure_length_us"][step_index]
    ):
      self.measure_length = step_args["tx_measure_length_us"][step_index]

    if (
        "tx_measure_offset_us" in step_args
        and step_args["tx_measure_offset_us"][step_index]
    ):
      self.measure_offset = step_args["tx_measure_offset_us"][step_index]

    # Configure any parameters not set yet based on technology defined
    if (
        self.filter
        and self.bandwidth
        and self.step_length
        and self.measure_length
        and self.measure_offset
    ):
      return
    technology = step_args["technology"][step_index]
    if technology == rf.Technology.NR5G_SUB6:
      # Note, bandwidth must be specified
      if self.filter is None:
        self.filter = "BANDpass"
      if self.step_length is None:
        self.step_length = 1000  # 1 NR5G SUB6 sub-frame
      if self.measure_length is None:
        self.measure_length = 950  # 25usec guard band on each side
      if self.measure_offset is None:
        self.measure_offset = 25  # 25usec guard band
      if self.bandwidth is None:
        self.bandwidth = self.bw_to_hz(step_args["tx_bandwidth"][step_index])
    elif technology == rf.Technology.LTE:
      # Note, bandwidth must be specified
      if self.filter is None:
        self.filter = "BANDpass"
      if self.step_length is None:
        self.step_length = 1000  # 1 LTE sub-frame
      if self.measure_length is None:
        self.measure_length = 950  # 25usec guard band on each side
      if self.measure_offset is None:
        self.measure_offset = 25  # 25usec guard band
      if self.bandwidth is None:
        self.bandwidth = self.bw_to_hz(step_args["tx_bandwidth"][step_index])
    elif technology == rf.Technology.WCDMA:
      if self.filter is None:
        self.filter = "BANDpass"
      if self.bandwidth is None:
        self.bandwidth = 5 * 1e6
      if self.step_length is None:
        self.step_length = 666.6667  # 1 slot
      if self.measure_length is None:
        self.measure_length = 616.667  # 25usec guard band on each side
      if self.measure_offset is None:
        self.measure_offset = 25  # 25usec guard band
    elif technology == rf.Technology.GSM:
      if self.filter is None:
        self.filter = "GAUSs"
      if self.bandwidth is None:
        self.bandwidth = 1 * 1e6
      if self.step_length is None:
        self.step_length = 576.9231000  # 1 timeslot
      if self.measure_length is None:
        self.measure_length = 450.000  # 50usec guard band on each side
      if self.measure_offset is None:
        self.measure_offset = 50  # 50usec guard band
    elif technology == rf.Technology.CDMA:
      if self.filter is None:
        self.filter = "BANDpass"
      if self.bandwidth is None:
        self.bandwidth = 2 * 1e6
      if self.step_length is None:
        self.step_length = 1250
      if self.measure_length is None:
        self.measure_length = 1200
      if self.measure_offset is None:
        self.measure_offset = 25
    elif technology == rf.Technology.BT:
      if self.filter is None:
        self.filter = "BANDpass"
      if self.bandwidth is None:
        self.bandwidth = 2 * 1e6
      if self.step_length is None:
        self.step_length = 1250
      if self.measure_length is None:
        self.measure_length = 300
      if self.measure_offset is None:
        self.measure_offset = 25
    elif technology == rf.Technology.WIFI:
      if self.filter is None:
        self.filter = "BANDpass"
      if self.step_length is None:
        self.step_length = 1000
      if self.measure_length is None:
        self.measure_length = 950
      if self.measure_offset is None:
        self.measure_offset = 25
      if self.bandwidth is None:
        self.bandwidth = self.bw_to_hz(step_args["tx_bandwidth"][step_index])
    elif technology == rf.Technology.GPRF:
      raise ValueError(
        f"ListModeParameterSet error:  When technology is GPRF"
        f" all parameters must be defined for the ListModeParameterSet, but"
        f" some are not defined for step index {step_index}."
      )
    else:
      raise NotImplementedError(
        f"ListModeParameterSet error:  Technology {technology}"
        f" is not supported for step index {step_index}."
      )

  @classmethod
  def bw_to_hz(cls, bw):
    """Convert bandwidth argument enum/string value to frequency in Hz.

    Args:
      bw:  Bandwidth enum or string such as BW_10MHZ.

    Returns:
      Bandwidth frequency in Hz.
    """
    bw_hz = bw.split("_")[1]
    return int(float(bw_hz[:-3]) * 1e6)

  def to_scpi_cmds(self, equip):
    """Convert this parameter set to SCPI commands for a list mode measurement.

    Commands will be sent to the defined equip using SCPI manager.

    Args:
      equip:  RF equipment driver to send commands to.
    """
    cmds = [
      f"CONFigure:GPRF:MEAS:POWer:PSET:SLENgth"
      f" {self.index},{self.step_length}us",
      f"CONFigure:GPRF:MEAS:POWer:PSET:MLENgth"
      f" {self.index},{self.measure_length}us",
      f"TRIGger:GPRF:MEAS:POWer:PSET:OFFSet"
      f" {self.index},{self.measure_offset}us",
      f"CONFigure:GPRF:MEAS:POWer:PSET:FILTer:TYPE {self.index},{self.filter}",
      f"CONFigure:GPRF:MEAS:POWer:PSET:FILTer:{self.filter}:BWIDth"
      f" {self.index},{self.bandwidth}",
    ]

    scpi_cmds = ScpiCommandManager(equip=equip, batch_mode=True)
    for cmd in cmds:
      scpi_cmds.add_command(cmd)
    scpi_cmds.run()
