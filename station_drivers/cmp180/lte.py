"""Implementation of CMP180 LTE measurement module."""
import collections
import logging
import math
from typing import List
from typing import Union
from cte_test.common.equipment.base_equipment import scpi_reading_to_float
from cte_test.common.equipment.base_rf import error as rf_error
from cte_test.common.equipment.base_rf.base_rf_module import RfProcessStartInfo
from cte_test.common.equipment.base_rf.lte import BaseLte
from cte_test.common.equipment.base_rf.lte import TxMeasureStatisticCount
from cte_test.common.lib.toolkit.rf.lte import AclrResults
from cte_test.common.lib.toolkit.rf.lte import Bandwidth
from cte_test.common.lib.toolkit.rf.lte import DemodulatedPowerResults
from cte_test.common.lib.toolkit.rf.lte import EvmResults
from cte_test.common.lib.toolkit.rf.lte import EvmSpectrumFlatnessResults
from cte_test.common.lib.toolkit.rf.lte import FrequencyErrorResults
from cte_test.common.lib.toolkit.rf.lte import InbandEmissionsResults
from cte_test.common.lib.toolkit.rf.lte import IqOriginOffsetResults
from cte_test.common.lib.toolkit.rf.lte import MagnitudeErrorResults
from cte_test.common.lib.toolkit.rf.lte import Modulation
from cte_test.common.lib.toolkit.rf.lte import OccupiedBandwidthResults
from cte_test.common.lib.toolkit.rf.lte import PhaseErrorResults
from cte_test.common.lib.toolkit.rf.lte import PowerResults
from cte_test.common.lib.toolkit.rf.lte import SpectrumEmissionsMaskResults
from cte_test.common.lib.toolkit.rf.lte import TimeErrorResults
from cte_test.common.lib.toolkit.rf.lte import TxMeasurementType
from cte_test.common.lib.toolkit.rf.lte.defines import earfcn_to_freq
from cte_test.common.lib.toolkit.rf.lte.defines import is_tdd_band
from station_drivers.cmp180.define import RfPort
from station_drivers.cmp180.measure import Measure
from station_drivers.cmp180.measure import list_mode_load_args

class Lte(BaseLte, Measure):
  """CMP180 LTE Measurement module."""

  def __init__(
      self,
      equip,
      log_to_file: Union[str, None] = None,
      log_to_console: bool = False,
      min_log_level: int = logging.INFO,
  ):
    """Create and initialize equipment CMP180 LTE measure module object.

    Args:
      equip:  CMP180 base equipment object.
      log_to_file:  Log file path to send log messages to.  Set to None to
        disable logging to a file.  Set to 'default', to log to default file
        path which will be put in same directory path as the parent equip.
        logger
        and the file name will be equip-rf-<tech>.log.
      log_to_console:  Set to True to enable logging to console window.
      min_log_level:  Minimum log level for a log message to send to the log
        handlers of the log channel.  Any log message at a log level below this
        will be ignored.
    """
    BaseLte.__init__(
      self,
      equip=equip,
      log_to_file=log_to_file,
      log_to_console=log_to_console,
      min_log_level=min_log_level,
    )
    Measure.__init__(self, base=equip, tech_cmd='LTE')
    self._modulation_measure_results = None
    self._meas_subframes = None
    self._meas_statistical_counts = None

  def init(self) -> None:
    """Performs any required initialization before the measurement function is

    used.
    """
    self.logger.info('Init LTE Measurement')
    self.reset()
    self.set_rf_port(RfPort.RF1_1)
    self.set_external_attenuation(attenuation=0)
    self.disable_all_measurements()
    self.set_trigger_source(trigger_source='Free Run (Fast Sync)')
    self.set_trigger_sync_mode(sync_mode='ENH')
    self.set_trigger_min_time_gap(min_time=1)
    self.set_trigger_timeout(timeout_s=5)
    self.set_measurement_repetition(repetition='SINGleshot')
    self.set_measure_on_exception(enable=True)
    self.set_measure_sub_frames(
      subframe_offset=0, subframe_count=1, meas_subframe=0
    )
    self.set_bandwidth(bandwidth_mhz=Bandwidth.BW_10MHZ)
    self.set_auto_rb(on_off=False)
    self.set_expected_power(power_dbm=28, user_margin=10)
    self.set_channel_type(channel_type='PUSCh')
    statistics_count = TxMeasureStatisticCount(
      power=1, modulation=1, spectrum_emissions_mask=1, aclr=1
    )
    self.set_tx_measurement_statistic_count(statistics_count)
    # Turn-off frequency error limit for RF mode testing which is not
    # synchronized with the downlink so frequency error will be higher; this is
    # to prevent IBE from reporting 100% out of tolerance even though RB powers
    # are good
    self._add_scpi('CONFigure:LTE:MEAS:MEValuation:LIMit:QPSK:FERRor OFF')
    self._add_scpi('CONFigure:LTE:MEAS:MEValuation:LIMit:QAM16:FERRor OFF')
    self._add_scpi('CONFigure:LTE:MEAS:MEValuation:LIMit:QAM64:FERRor OFF')
    self._add_scpi('CONFigure:LTE:MEAS:MEValuation:LIMit:QAM256:FERRor OFF')
    self._add_scpi(add_opc=True)
    self.base.scpi_manager.run()
    sys_error_message = self.base.check_error()
    if sys_error_message:
      raise rf_error.SystemConfigError(sys_error_message)
    self.logger.info('Completed initializing LTE measurement.')

  def reset(self) -> None:
    """Reset the LTE measurement function"""
    self.clear_state_tracking()
    self._add_scpi("SYST:RESET 'LTE Meas';*OPC?")

  def clear_state_tracking(self):
    """Clear state tracking for LTE module."""
    self._meas_subframes = None
    self._meas_statistical_counts = None
    self._modulation_measure_results = None

  def set_external_attenuation(self, attenuation: float) -> None:
    """Set the external attenuation on LTE measurement module.

    Args:
        attenuation: external attenuation power in dB.
    """
    self._add_scpi(f'CONF:LTE:MEAS:RFS:EATT {attenuation}')

  def set_band(self, band: int) -> None:
    """Configure the test band.

    Args:
      band: LTE band number defined in 3GPP.
    """
    if is_tdd_band(band):
      self._add_scpi('CONF:LTE:MEAS:DMODe TDD')
    else:
      self._add_scpi('CONF:LTE:MEAS:DMODe FDD')
    self._add_scpi(f'CONF:LTE:MEAS:BAND OB{band};*OPC?')

  def set_channel(self, channel: int) -> None:
    """configure testing channel.

    Args:
      channel: LTE channel number defined in 3GPP.
    """
    self._add_scpi(f'CONF:LTE:MEAS:RFS:FREQ {channel}CH')

  def set_frequency(self, frequency_hz: int) -> None:
    """configure the Uplink testing frequency in Hz.

    Args:
      frequency_hz: uplink frequency in Hz for RF analyzer.
    """
    self._add_scpi(f'CONF:LTE:MEAS:RFS:FREQ {frequency_hz}')

  def set_bandwidth(self, bandwidth_mhz: Union[int, float, Bandwidth]) -> None:
    """configure testing bandwidth.

    Args:
      bandwidth_mhz: uplink bandwidth for measurement.
    """
    if not isinstance(bandwidth_mhz, Bandwidth):
      bandwidth_mhz = Bandwidth(int(bandwidth_mhz * 1e6))
    self._add_scpi(
      'CONFigure:LTE:MEASurement:MEValuation:'
      f'CBAN B{int(bandwidth_mhz.value / 1e5):03d}'
    )

  def set_modulation(self, modulation: Union[str, Modulation]) -> None:
    """configure testing modulation.

    Args:
      modulation: QPSK/16QAM/64QAM/256QAM.
    """
    # Set modulation
    cmd_mod = self._modulation_to_cmd(modulation)
    self._add_scpi(f'CONF:LTE:MEAS:MEV:MOD:MSCH {cmd_mod}')

  def set_tx_rb_allocation(self, rb_number: int, rb_start_pos: int) -> None:
    """configure testing tx resource block (RB) detection.

    Args:
      rb_number: number of rb.
      rb_start_pos: rb start position.
    """
    self._add_scpi('CONF:LTE:MEAS:MEV:RBAL:AUTO OFF')
    self._add_scpi(f'CONF:LTE:MEAS:MEV:RBAL:NRB {rb_number}')
    self._add_scpi(f'CONF:LTE:MEAS:MEV:RBAL:ORB {rb_start_pos}')

  def set_auto_rb(self, on_off: bool) -> None:
    """configure the auto rb flag.

    Args:
      on_off: true/false to enable/disable auto rb.
    """
    if on_off:
      self._add_scpi('CONF:LTE:MEAS:MEV:RBAL:AUTO ON')
    else:
      self._add_scpi('CONF:LTE:MEAS:MEV:RBAL:AUTO OFF')

  def set_tx_expected_power(
      self, power_dbm: Union[float, int], user_margin: Union[float, None] = None
  ) -> None:
    """configure expected transmitted power from device.

    Args:
      power_dbm: input power of CMP180 expect
      user_margin: margin power to expected power.
    """
    self.set_expected_power(power_dbm=power_dbm, user_margin=user_margin)

  def set_trigger_timeout(self, timeout_s: Union[float, int]) -> None:
    """configure VSA trigger timeout, unit: seconds.

    Args:
      timeout_s: trigger timeout in second.
    """
    # Set trigger timeout in seconds
    self._add_scpi(f'TRIG:LTE:MEAS:MEV:TOUT {timeout_s}s')

  def set_trigger_source(self, trigger_source: str) -> None:
    """configure VSA trigger source."""
    self._add_scpi(f"TRIG:LTE:MEAS:MEV:SOUR '{trigger_source}'")

  def set_trigger_slope(self, slope: str) -> None:
    """configure VSA trigger slope.

    Args:
      slope: trigger slope defined in CMP180.
    """
    self._add_scpi(f'TRIG:LTE:MEAS:MEV:SLOP {slope}')

  def set_trigger_threshold(self, threshold: float) -> None:
    """configure VSA trigger threshold in dB.

    Args:
      threshold: trigger threshold defined in CMP180.
    """
    self._add_scpi(f'TRIG:LTE:MEAS:MEV:THR {threshold}')

  def set_trigger_min_time_gap(
      self,
      min_time: int
  ) -> None:
    """Configure VSA trigger minimum time gap in slots.

    The trigger min time gap is the amount of time the power must be below the
    trigger threshold before going back over the trigger threshold to consider
    as a valid trigger event.

    Args:
      min_time: Trigger min time gap in slots.
    """
    self._add_scpi(f'TRIG:LTE:MEAS:MEV:MGAP {min_time}')

  def set_trigger_delay(self, delay: float) -> None:
    """configure VSA trigger delay in second.

    Args:
      delay: trigger delay defined in CMP180.
    """
    self._add_scpi(f'TRIG:LTE:MEAS:MEV:DEL {delay}')

  def set_trigger_sync_mode(self, sync_mode: str) -> None:
    """configure VSA trigger search window size - normal or enhanced

    Args:
      sync_mode: sync mode defined in CMP180.
    """
    self._add_scpi(f'TRIG:LTE:MEAS:MEV:SMOD {sync_mode}')

  def set_trigger_acquisition_mode(self, acquisition_mode: str) -> None:
    """configure VSA trigger acquisition mode - slot or subframe

    Args:
      acquisition_mode: trigger acquisition mode defined in CMP180.
    """
    self._add_scpi(f'TRIG:LTE:MEAS:MEV:AMOD {acquisition_mode}')

  def set_measure_sub_frames(
      self, subframe_offset: int, subframe_count: int, meas_subframe: int
  ) -> None:
    """Configure measurement sub-frames.

    Args:
      subframe_offset: subframe offset defined in CMP180.
      subframe_count: subframe count defined in CMP180.
      meas_subframe: measurement subframe defined in CMP180.
    """
    if (subframe_offset, subframe_count, meas_subframe) != self._meas_subframes:
      self._add_scpi(
        'CONFigure:LTE:MEASurement:MEValuation:MSUBframes '
        f'{subframe_offset}, {subframe_count}, {meas_subframe}'
      )
      self._meas_subframes = subframe_offset, subframe_count, meas_subframe

  def set_measurement_repetition(self, repetition: str) -> None:
    """Configure the repetition to single or repeat of  LTE measurement

    Args:
      repetition: measurement repetition defined in CMP180.
    """
    self._add_scpi(
      f'CONFigure:LTE:MEASurement:MEValuation:REPetition {repetition}'
    )

  def set_measure_on_exception(self, enable: bool):
    """Specifies whether measurement results identified as faulty or inaccurate

    are rejected.
    """
    enable_cmd = 'ON' if enable else 'OFF'
    self._add_scpi(f'CONF:LTE:MEAS:MEV:MOEX {enable_cmd}')

  def set_tx_measurement_statistic_count(
      self, statistic_count: TxMeasureStatisticCount
  ) -> None:
    """configure the measurement statistic count

    Args:
      statistic_count: measurement statistic counts.
    """
    if statistic_count != self._meas_statistical_counts:
      self._add_scpi(f'CONF:LTE:MEAS:MEV:SCO:POW {statistic_count.power}')
      self._add_scpi(
        f'CONFigure:LTE:MEAS:MEV:SCO:SPECtrum:ACLR {statistic_count.aclr}'
      )
      self._add_scpi(
        'CONFigure:LTE:MEAS:MEV:SCO:SPEctrum:SEM'
        f' {statistic_count.spectrum_emissions_mask}'
      )
      self._add_scpi(f'CONF:LTE:MEAS:MEV:SCO:MOD {statistic_count.modulation}')
      self._meas_statistical_counts = statistic_count

  def set_channel_type(self, channel_type: str) -> None:
    """configure the channel type used for measurement

    Args:
      channel_type: LTE channel type defined in CMP180.
    """
    self._add_scpi(f'CONF:LTE:MEAS:MEV:CTYP {channel_type}')

  def disable_all_measurements(self) -> None:
    """Disable all LTE measurements"""
    self._measurements_enabled.clear()
    self._add_scpi(
      'CONF:LTE:MEAS:MEV:RES:ALL OFF,OFF,OFF,OFF,OFF,OFF,'
      'OFF,OFF,OFF,OFF,OFF,OFF,OFF,OFF'
    )

  def enable_measurements(self, category: List[TxMeasurementType]) -> None:
    """enable Tx measurement by measurement categories

      Configure the measurements to turn on/off
      CONFigure:LTE:MEAS<i>:MEValuation:RESult[:ALL] <EVM>, <MagnitudeError>,
      <PhaseError>, <InbandEmissions>,<EVMversusC>, <IQ>, <EquSpecFlatness>,
      <TXMeasurement>, <SpecEmMask>, <ACLR>[,<RBAllocTable>, <PowerMonitor>,
      <BLER>, <PowerDynamics>]

    Args:
      category: measurement required to be enabled.

    Raises:
      Value Error:  unknown measurement type error.
    """
    self.logger.info('Configuring the measurements of LTE analyzer')
    self._measurements_enabled = category.copy()
    meas_states = ['OFF'] * 14
    for measurement in category:
      if measurement == TxMeasurementType.POWER:
        meas_states[11] = 'ON'  # <PowerMonitor>
      elif measurement == TxMeasurementType.ACLR:
        meas_states[9] = 'ON'  # <ACLR>
      elif measurement == TxMeasurementType.OCCUPIED_BANDWIDTH:
        meas_states[8] = 'ON'  # <SpecEmMask>
      elif measurement == TxMeasurementType.SPECTRUM_EMISSIONS_MASK:
        meas_states[8] = 'ON'  # <SpecEmMask>
      elif measurement == TxMeasurementType.EVM:
        meas_states[0] = 'ON'  # <EVM>
      elif measurement == TxMeasurementType.IQ_ORIGIN_OFFSET:
        meas_states[0] = 'ON'  # <EVM>
      elif measurement == TxMeasurementType.FREQUENCY_ERROR:
        meas_states[0] = 'ON'  # <EVM>
      elif measurement == TxMeasurementType.EVM_SPECTRUM_FLATNESS:
        meas_states[6] = 'ON'  # <EquSpecFlatness>
      elif measurement == TxMeasurementType.INBAND_EMISSIONS:
        meas_states[3] = 'ON'  # <InbandEmissions>
      elif measurement == TxMeasurementType.PHASE_ERROR:
        meas_states[2] = 'ON'  # <PhaseError>
      elif measurement == TxMeasurementType.MAGNITUDE_ERROR:
        meas_states[1] = 'ON'  # <MagnitudeError>
      elif measurement == TxMeasurementType.TIMING_ERROR:
        meas_states[0] = 'ON'  # <TimingError>
      elif measurement == TxMeasurementType.DEMODULATED_POWER:
        meas_states[0] = 'ON'  # <ModulationTxP>
      else:
        raise ValueError(f'unknown measurement type {measurement}')
    meas_state_list = ','.join(f'{meas_state}' for meas_state in meas_states)
    # Send the build up multi-command stream
    self._add_scpi(f'CONF:LTE:MEAS:MEV:RES:ALL {meas_state_list}', add_opc=True)
    self.logger.info('Configuring the analyzer LTE Tx has completed.')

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
    self.base.scpi_manager.run()
    if except_on_error:
      sys_error_message = self.base.check_error()
      if sys_error_message:
        raise rf_error.SystemConfigError(sys_error_message)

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

    # Set measure cycle if specified
    if 'tx_meas_cycle_total_subframes' in measure_info.args:
      self.set_measure_sub_frames(
        subframe_offset=0,
        subframe_count=measure_info.args['tx_meas_cycle_total_subframes'],
        meas_subframe=measure_info.args['tx_meas_cycle_subframe_to_process'],
      )
    # Set the total measurement cycles to run (statistical count) if specified
    if 'tx_meas_cycles' in measure_info.args:
      total_cycles = measure_info.args['tx_meas_cycles']
      statistics_count = TxMeasureStatisticCount(
        power=total_cycles, modulation=total_cycles,
        spectrum_emissions_mask=total_cycles, aclr=total_cycles
      )
      self.set_tx_measurement_statistic_count(statistics_count)

    self.start_measurement()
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
      return self.wait_for_meas_start(timeout)

    return self.base.wait_for_ready(**kwargs)

  def fetch(self, except_on_error: bool = True) -> dict:
    """Fetch LTE measurement results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      All LTE measurement results fetched from equipment.

    Raises:
      Value Error:  unknown measurement type error.
      Reliability Error: Reliability Indicator Error.
    """
    measurement_results = {}
    self._modulation_measure_results = None
    try:
      if self.is_list_mode_on:
        measurement_results = self.list_mode_fetch()
      else:
        for measurement in self._measurements_enabled:
          if measurement == TxMeasurementType.POWER:
            measurement_results[measurement] = self._tx_power_measurement(
              except_on_error=except_on_error
            )
          elif measurement == TxMeasurementType.OCCUPIED_BANDWIDTH:
            measurement_results[measurement] = self._obw_measurement(
              except_on_error=except_on_error
            )
          elif measurement == TxMeasurementType.ACLR:
            measurement_results[measurement] = self._aclr_measurement(
              except_on_error=except_on_error
            )
          elif measurement == TxMeasurementType.SPECTRUM_EMISSIONS_MASK:
            measurement_results[measurement] = self._sem_measurement(
              except_on_error=except_on_error
            )
          elif measurement == TxMeasurementType.EVM:
            measurement_results[measurement] = self._evm_measurement(
              except_on_error=except_on_error
            )
          elif measurement == TxMeasurementType.FREQUENCY_ERROR:
            measurement_results[measurement] = self._ferr_measurement(
              except_on_error=except_on_error
            )
          elif measurement == TxMeasurementType.TIMING_ERROR:
            measurement_results[measurement] = self._terr_measurement(
              except_on_error=except_on_error
            )
          elif measurement == TxMeasurementType.EVM_SPECTRUM_FLATNESS:
            measurement_results[measurement] = self._esf_measurement(
              except_on_error=except_on_error
            )
          elif measurement == TxMeasurementType.INBAND_EMISSIONS:
            measurement_results[measurement] = self._ibe_measurement(
              except_on_error=except_on_error
            )
          elif measurement == TxMeasurementType.IQ_ORIGIN_OFFSET:
            measurement_results[measurement] = self._iqoo_measurement(
              except_on_error=except_on_error
            )
          elif measurement == TxMeasurementType.PHASE_ERROR:
            measurement_results[measurement] = self._perr_measurement(
              except_on_error=except_on_error
            )
          elif measurement == TxMeasurementType.MAGNITUDE_ERROR:
            measurement_results[measurement] = self._merr_measurement(
              except_on_error=except_on_error
            )
          elif measurement == TxMeasurementType.DEMODULATED_POWER:
            measurement_results[measurement] = self._mod_txp_measurement(
              except_on_error=except_on_error
            )
          else:
            raise ValueError(f'unknown measurement type {measurement}')
    finally:
      self.stop_measurement()
      self._measurements_enabled.clear()
    return measurement_results

  def _tx_power_measurement(
      self, except_on_error: bool = True
  ) -> PowerResults:
    """CMP180 max tx power measurement, fetch the max tx power measurement

    results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      LTE TX power measurement results.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    measure_results = self._fetch_measurement(
      fetch_command='FETCh:LTE:MEAS:MEV:PMON:AVER?',
      retry_count=self.base.power_auto_range.retry_count,
      ignore_sync_error=self.ignore_sync_error,
      except_on_error=except_on_error,
    )
    txp_measure_results = PowerResults(
      power_dbm=scpi_reading_to_float(measure_results[2]),
    )
    return txp_measure_results

  def _ibe_measurement(
      self, except_on_error: bool = True
  ) -> InbandEmissionsResults:
    """CMP180 IBE measurement, fetch the ibe measurement results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      LTE IBE measurement results.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    measure_results = self._fetch_measurement(
      fetch_command=(
        'FETCh:LTE:MEASurement:MEValuation:IEMission:MARGin:AVERage?'
      ),
      retry_count=self.base.power_auto_range.retry_count,
      except_on_error=except_on_error,
    )

    # Log the individual resource block (RB) powers
    rb_powers = self._fetch_measurement(
      fetch_command=(
        'FETCh:LTE:MEAS:MEValuation:TRACe:IEMissions?'
      ),
      retry_count=self.base.power_auto_range.retry_count,
      except_on_error=except_on_error,
    )
    for rb_index in range(1, len(rb_powers)):
      self.logger.info(
        'IBE RB#%s power=%s dB', rb_index - 1, rb_powers[rb_index]
      )

    ibe_measure_results = InbandEmissionsResults(
      inband_emissions_pass_fail=scpi_reading_to_float(measure_results[1]),
    )
    return ibe_measure_results

  def _obw_measurement(
      self, except_on_error: bool = True
  ) -> OccupiedBandwidthResults:
    """CMP180 OBW measurement, fetch the obw measurement results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      LTE OBW measurement results.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    measure_results = self._fetch_measurement(
      fetch_command='FETCH:LTE:MEASurement:MEValuation:SEMask:AVERage?',
      retry_count=self.base.power_auto_range.retry_count,
      except_on_error=except_on_error,
    )
    obw_hz = scpi_reading_to_float(measure_results[2])
    if isinstance(obw_hz, float):
      obw_mhz = obw_hz * 1e-6
    else:
      obw_mhz = obw_hz
    obw_measure_results = OccupiedBandwidthResults(
      occupied_bandwidth_mhz=obw_mhz
    )
    return obw_measure_results

  def _evm_measurement(
      self, except_on_error: bool = True
  ) -> EvmResults:
    """CMP180 EVM measurement, fetch the evm measurement results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      LTE EVM measurement results.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    if self._modulation_measure_results is None:
      measure_results = self._fetch_measurement(
        fetch_command='FETCh:LTE:MEASurement:MEValuation:MODulation:AVERage?',
        retry_count=self.base.power_auto_range.retry_count,
        except_on_error=except_on_error,
      )
      self._modulation_measure_results = measure_results
    else:
      measure_results = self._modulation_measure_results

    evm_low_window_pct = scpi_reading_to_float(measure_results[2])
    evm_high_window_pct = scpi_reading_to_float(measure_results[3])
    evm_measure_results = EvmResults(
      evm_pct=max(evm_low_window_pct, evm_high_window_pct),
      evm_low_window_pct=evm_low_window_pct,
      evm_high_window_pct=evm_high_window_pct,
      evm_peak_low_window_pct=scpi_reading_to_float(measure_results[4]),
      evm_peak_high_window_pct=scpi_reading_to_float(measure_results[5]),
      evm_dmrs_low_window_pct=scpi_reading_to_float(measure_results[20]),
      evm_dmrs_high_window_pct=scpi_reading_to_float(measure_results[21]),
      evm_srs_pct=scpi_reading_to_float(measure_results[28]),
    )
    return evm_measure_results

  def _iqoo_measurement(
      self, except_on_error: bool = True
  ) -> IqOriginOffsetResults:
    """CMP180 IQ Offset measurement, fetch the evm measurement results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      LTE IQOO power measurement results.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    if self._modulation_measure_results is None:
      measure_results = self._fetch_measurement(
        fetch_command='FETCh:LTE:MEASurement:MEValuation:MODulation:AVERage?',
        retry_count=self.base.power_auto_range.retry_count,
        except_on_error=except_on_error,
      )
      self._modulation_measure_results = measure_results
    else:
      measure_results = self._modulation_measure_results

    iqoo_measure_results = IqOriginOffsetResults(
      iq_origin_offset_db=scpi_reading_to_float(measure_results[14]),
      gain_imbalance_db=scpi_reading_to_float(measure_results[26]),
      quadrature_error_deg=scpi_reading_to_float(measure_results[27]),
    )
    return iqoo_measure_results

  def _ferr_measurement(
      self, except_on_error: bool = True
  ) -> FrequencyErrorResults:
    """CMP180 FERR measurement, fetch the ferr measurement results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      LTE FERR measurement results.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    if self._modulation_measure_results is None:
      measure_results = self._fetch_measurement(
        fetch_command='FETCh:LTE:MEASurement:MEValuation:MODulation:AVERage?',
        retry_count=self.base.power_auto_range.retry_count,
        except_on_error=except_on_error,
      )
      self._modulation_measure_results = measure_results
    else:
      measure_results = self._modulation_measure_results

    center_freq_hz = float(
      self.base.scpi_manager.query(
        'CONFigure:LTE:MEASurement:RFSettings:FREQuency?'
      )
    )

    freq_error_hz = scpi_reading_to_float(measure_results[15])
    if isinstance(freq_error_hz, float):
      freq_error_ppm = freq_error_hz * 1E6 / float(center_freq_hz)
    else:
      freq_error_ppm = 'INV'
    ferr_measure_results = FrequencyErrorResults(
      frequency_error_mhz=freq_error_hz / 1E6,
      frequency_error_ppm=freq_error_ppm,
    )
    return ferr_measure_results

  def _terr_measurement(
      self, except_on_error: bool = True
  ) -> TimeErrorResults:
    """CMP180 TERR measurement, fetch the terr measurement results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      LTE TERR measurement results.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    if self._modulation_measure_results is None:
      measure_results = self._fetch_measurement(
        fetch_command='FETCh:LTE:MEASurement:MEValuation:MODulation:AVERage?',
        retry_count=self.base.power_auto_range.retry_count,
        except_on_error=except_on_error,
      )
      self._modulation_measure_results = measure_results
    else:
      measure_results = self._modulation_measure_results

    terr_measure_results = TimeErrorResults(
      timing_error_usec=scpi_reading_to_float(measure_results[16]),
    )
    return terr_measure_results

  def _esf_measurement(
      self, except_on_error: bool = True
  ) -> EvmSpectrumFlatnessResults:
    """CMP180 ESF measurement, fetch the esf measurement results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      LTE ESF measurement results.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    measure_results = self._fetch_measurement(
      fetch_command='FETCh:LTE:MEASurement:MEValuation:ESFLatness:AVERage?',
      retry_count=self.base.power_auto_range.retry_count,
      except_on_error=except_on_error,
    )
    efs_measure_results = EvmSpectrumFlatnessResults(
      spectrum_flatness_rp1_db=scpi_reading_to_float(measure_results[2]),
      spectrum_flatness_rp2_db=scpi_reading_to_float(measure_results[3]),
      spectrum_flatness_maxr1_minr2_db=scpi_reading_to_float(
        measure_results[4]),
      spectrum_flatness_maxr2_minr1_db=scpi_reading_to_float(
        measure_results[5]),
    )
    return efs_measure_results

  def _aclr_measurement(
      self, except_on_error: bool = True
  ) -> AclrResults:
    """CMP180 ACLR measurement, fetch the aclr measurement results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      LTE ACLR measurement results.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    measure_results = self._fetch_measurement(
      fetch_command='FETCh:LTE:MEASurement:MEValuation:ACLR:AVERage?',
      retry_count=self.base.power_auto_range.retry_count,
      except_on_error=except_on_error,
    )
    aclr_measure_results = AclrResults(
      aclr_utra2_pos_dbc=scpi_reading_to_float(measure_results[7]),
      aclr_utra1_pos_dbc=scpi_reading_to_float(measure_results[6]),
      aclr_eutra_pos_dbc=scpi_reading_to_float(measure_results[5]),
      aclr_utra1_neg_dbc=scpi_reading_to_float(measure_results[2]),
      aclr_utra2_neg_dbc=scpi_reading_to_float(measure_results[1]),
      aclr_eutra_neg_dbc=scpi_reading_to_float(measure_results[3]),
    )
    return aclr_measure_results

  def _sem_measurement(
      self, except_on_error: bool = True
  ) -> SpectrumEmissionsMaskResults:
    """CMP180 SEM measurement, fetch the sem measurement results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      LTE SEM measurement results.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    measure_results = self._fetch_measurement(
      fetch_command='FETCh:LTE:MEASurement:MEValuation:SEMask:MARGin?',
      retry_count=self.base.power_auto_range.retry_count,
      except_on_error=except_on_error,
    )
    sem_measure_results = SpectrumEmissionsMaskResults(
      sem_pass_fail=scpi_reading_to_float(measure_results[1])
    )
    return sem_measure_results

  def _perr_measurement(
      self, except_on_error: bool = True
  ) -> PhaseErrorResults:
    """CMP180 phase error measurement, fetch the phase error measurement

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      LTE PERR measurement results.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    if self._modulation_measure_results is None:
      measure_results = self._fetch_measurement(
        fetch_command='FETCh:LTE:MEASurement:MEValuation:MODulation:AVERage?',
        retry_count=self.base.power_auto_range.retry_count,
        except_on_error=except_on_error,
      )
      self._modulation_measure_results = measure_results
    else:
      measure_results = self._modulation_measure_results

    perr_measure_results = PhaseErrorResults(
      phase_error_low_window_deg=scpi_reading_to_float(measure_results[10]),
      phase_error_high_window_deg=scpi_reading_to_float(measure_results[11]),
      phase_error_peak_low_window_deg=scpi_reading_to_float(
        measure_results[12]),
      phase_error_peak_high_window_deg=scpi_reading_to_float(
        measure_results[13]),
      phase_error_dmrs_low_window_deg=scpi_reading_to_float(
        measure_results[24]),
      phase_error_dmrs_high_window_deg=scpi_reading_to_float(
        measure_results[25]),
    )
    return perr_measure_results

  def _merr_measurement(
      self, except_on_error: bool = True
  ) -> MagnitudeErrorResults:
    """CMP180 magnitude error measurement, fetch the magnitude error

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      LTE MERR measurement results.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    if self._modulation_measure_results is None:
      measure_results = self._fetch_measurement(
        fetch_command='FETCh:LTE:MEASurement:MEValuation:MODulation:AVERage?',
        retry_count=self.base.power_auto_range.retry_count,
        except_on_error=except_on_error,
      )
      self._modulation_measure_results = measure_results
    else:
      measure_results = self._modulation_measure_results

    merr_measure_results = MagnitudeErrorResults(
      magnitude_error_low_window_db=scpi_reading_to_float(measure_results[6]),
      magnitude_error_high_window_db=scpi_reading_to_float(
        measure_results[7]
      ),
      magnitude_error_peak_low_window_db=scpi_reading_to_float(
        measure_results[8]
      ),
      magnitude_error_peak_high_window_db=scpi_reading_to_float(
        measure_results[9]
      ),
      magnitude_error_dmrs_low_window_db=scpi_reading_to_float(
        measure_results[22]
      ),
      magnitude_error_dmrs_high_window_db=scpi_reading_to_float(
        measure_results[23]
      ),
    )
    return merr_measure_results

  def _mod_txp_measurement(
      self, except_on_error: bool = True
  ) -> DemodulatedPowerResults:
    """CMP180 demodulated power measurement, fetch the demodulated power

    measurement results.

    Args:
      except_on_error:  Set to True to raise exception if error occurs. Set to
        False to silently fail with no raised exception and instead the returned
        process info object will contain the error exception.

    Returns:
      LTE modulated TX power measurement results.

    Raises:
      Reliability Error: Reliability Indicator Error.
    """
    if self._modulation_measure_results is None:
      measure_results = self._fetch_measurement(
        fetch_command='FETCh:LTE:MEASurement:MEValuation:MODulation:AVERage?',
        retry_count=self.base.power_auto_range.retry_count,
        except_on_error=except_on_error,
      )
      self._modulation_measure_results = measure_results
    else:
      measure_results = self._modulation_measure_results

    mod_txp_measure_results = DemodulatedPowerResults(
      tx_peak_power_dbm=scpi_reading_to_float(measure_results[18]),
      tx_rb_power_dbm=scpi_reading_to_float(measure_results[19]),
    )
    return mod_txp_measure_results

  def _modulation_to_cmd(self, modulation: Modulation) -> str:
    """Convert modulation parameter to SCPI command field

    Args:
      modulation:  Modulation to convert to SCPI command field.

    Returns:
      Modulation field value for SCPI command.
    """
    if modulation == Modulation.MOD_QPSK:
      cmd_mod = 'QPSK'
    elif modulation == Modulation.MOD_16QAM:
      cmd_mod = 'Q16'
    elif modulation == Modulation.MOD_64QAM:
      cmd_mod = 'Q64'
    elif modulation == Modulation.MOD_256QAM:
      cmd_mod = 'Q256'
    else:
      raise ValueError(
        f'_modulation_to_cmd error:  Modulation {modulation.name} '
        'not supported.'
      )
    return cmd_mod

  def teardown(self) -> None:
    """Perform any clean-up tasks for the most recent task that was executed."""
    if self.is_list_mode_on:
      self._add_scpi('CONF:LTE:MEAS:MEV:LIST OFF', add_opc=True)
    self.is_list_mode_on = False
    super().teardown()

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
    # Load the list mode step arguments if specified
    if step_args_file_path and not step_args:
      step_args = list_mode_load_args(step_args_file_path)

    # Config RF signal generator list mode if Rx arguments are present in the
    # step args dictionary; use rx_power_dbm argument to detect Rx arguments
    if 'rx_power_dbm' in step_args and step_args['rx_power_dbm'][0]:
      self.base.gprf.rfgen.list_mode_config(
        step_args=step_args,
        sync_rf_gen_rf_anz=sync_rf_gen_rf_anz,
        retrigger_on_freq=retrigger_on_freq,
        timeout=timeout
      )

    self.logger.info('Configuring LTE signal analyzer list mode...')
    self.clear_list_mode_errors()
    self.list_mode_expected_time = 0
    trigger_rel_level = -20  # dB from reference level
    trigger_abs_level_low_limit = -40  # dBm
    total_steps = len(step_args['step_length_us'])

    # Set the LTE analyzer steps to run for the list mode sequence
    self._add_scpi(
      f'CONF:LTE:MEAS:MEV:LIST:LRAN 1,{total_steps}'
    )
    # Set analyzer to measure once
    self._add_scpi('CONF:LTE:MEAS:MEV:REP SING')
    # Set analyzer RF connector to be set for each step (segment)
    self._add_scpi('CONF:LTE:MEAS:MEV:LIST:CMWS:CMOD LIST')
    # Set to use trigger setting in each step (segment)
    self._add_scpi('TRIG:LTE:MEAS:MEV:LIST:MODE SEGM')
    # Set trigger synchronization search window to enhanced
    self._add_scpi('TRIG:LTE:MEAS:MEV:SMOD ENH')
    # Set trigger measurement synchronization to sub-frame boundary
    self._add_scpi('TRIG:LTE:MEAS:MEV:AMODe SUBF')
    # Set global trigger source to trigger on RF rise (IF POWER)
    self._add_scpi('TRIG:LTE:MEAS:MEV:SOUR \'IF POWER\'')
    # Set trigger threshold (dB); signal must rise above this for meas start
    self._add_scpi(f'TRIG:LTE:MEAS:MEV:THR {trigger_rel_level}')
    # Set trigger delay after trigger event
    self._add_scpi('TRIG:LTE:MEAS:MEV:DEL 0')
    # Trigger minimum gap in slots; amount of wait after power down period
    self._add_scpi('TRIG:LTE:MEAS:MEV:MGAP 2')
    # Set user margin in dB from expected nominal power level
    self._add_scpi('CONF:LTE:MEAS:RFS:UMAR 10')
    # Measure on exception
    self._add_scpi('CONF:LTE:MEAS:MEV:MOEX ON')
    # Set trigger timeout in seconds
    self._add_scpi(f'TRIG:LTE:MEAS:MEV:TOUT {timeout}s')
    # Measure interval 1 sub-frame for FDD
    # CONF:LTE:MEAS:MEV:MSUB <SubframeOffset>, <SubframeCount>, <MeasSubframe>
    self._add_scpi('CONF:LTE:MEAS:MEV:MSUB 0,1,0')
    # Measure all slots
    self._add_scpi('CONF:LTE:MEAS:MEV:MSL ALL')

    exp_pwrs = self._list_mode_build_expected_powers(step_args)
    prev_tx_freq_hz = None
    for step_index in range(0, total_steps):
      segment_index = step_index + 1
      band = int(step_args['band'][step_index])
      if is_tdd_band(band):
        duplex_mode = 'TDD'
      else:
        duplex_mode = 'FDD'
      # Get Tx frequency, if not specified, calculate based on UL channel
      tx_freq_mhz = step_args['tx_frequency_mhz'][step_index]
      if not tx_freq_mhz:
        tx_ch = int(step_args['tx_channel'][step_index])
        ch_band, _, tx_freq_mhz = earfcn_to_freq(tx_ch)
        if ch_band != band:
          raise ValueError(
            f'LTE list_mode_config error for step #{step_index}:'
            f'  Tx channel {tx_ch} is in band {ch_band}, but this step is'
            f' configured for band {band}.'
          )
        step_args['tx_frequency_mhz'][step_index] = tx_freq_mhz
      tx_freq_hz = int(float(tx_freq_mhz) * 1E6)

      bw_hz = Bandwidth[step_args['tx_bandwidth'][step_index]].value
      bw_mhz_x10 = int(float(bw_hz) / 1E5)
      step_length_us = int(step_args['step_length_us'][step_index])
      step_length_subframes = int(math.floor(step_length_us / 1000))
      meas_offset_us = int(step_args['tx_measure_offset_us'][step_index])
      meas_offset_subframes = int(math.floor(meas_offset_us / 1000))

      # Determine if trigger is needed for this step
      if step_index == 0:
        trigger = 'ON'
      elif tx_freq_hz != prev_tx_freq_hz and retrigger_on_freq:
        trigger = 'ON'
      else:
        trigger = 'OFF'

      # Check that the trigger absolute level is not close to noise floor
      if trigger == 'ON':
        trigger_abs_level = exp_pwrs[step_index] + trigger_rel_level
        if trigger_abs_level < trigger_abs_level_low_limit:
          raise ValueError(
            f'LTE list mode config error:  Step #{step_index} is set to'
            f' trigger with trigger absolute level of {trigger_abs_level}dBm'
            f' which is below the trigger_abs_level_low_limit of'
            f' {trigger_abs_level_low_limit} which can cause missed'
            f' triggering since it is close to the noise floor.'
            f'  Expected power = {exp_pwrs[step_index]}dBm'
            f', trigger_rel_level = {trigger_rel_level}dB'
          )

      # CONFigure:LTE:MEAS<i>:MEValuation:LIST:SEGMent<no>:SETup
      # <SegmentLength>, <Level>, <DuplexMode>, <Band>, <Frequency>,
      # <ChBandwidth>, <CyclicPrefix>, <ChannelType>, <RetriggerFlag>,
      # <EvaluatOffset>[, <NetworkSigValue>]
      self._add_scpi(
        f'CONF:LTE:MEAS:MEV:LIST:SEGM{segment_index}:SET'
        f' {step_length_subframes},{exp_pwrs[step_index]},{duplex_mode}'
        f',OB{band},{tx_freq_hz},B{bw_mhz_x10:03},NORM,PUSC,{trigger}'
        f',{meas_offset_subframes},NS01'
      )
      # Resource block allocation <auto>,<number of RBs>,<RF offset>
      rb_start_index = step_args['tx_rb_start_index'][step_index]
      total_active_rbs = step_args['tx_total_active_rbs'][step_index]
      self._add_scpi(
        f'CONF:LTE:MEAS:MEV:LIST:SEGM{segment_index}:RBAL OFF,'
        f'{total_active_rbs},{rb_start_index}'
      )
      # TDD segment configuration
      if duplex_mode == 'TDD':
        uldl_config = step_args['tdd_uplink_downlink_config'][step_index]
        self._add_scpi(
          f'CONFigure:LTE:MEAS:MEValuation:LIST:SEGM{segment_index}:'
          f'TDD {uldl_config}, 7'
        )
      # Set LTE analyzer RF input connector to use
      tx_rf_port = step_args['tx_rf_ports'][step_index]
      self._add_scpi(
        f'CONF:LTE:MEAS:MEV:LIST:SEGM{segment_index}:CMWS:CONN {tx_rf_port}'
      )
      # Enable defined measurements
      self.list_mode_measurements_enable(step_index, step_args)
      self.list_mode_expected_time = (
          self.list_mode_expected_time + step_length_us
      )
      if trigger == 'ON':
        self.list_mode_expected_time = self.list_mode_expected_time + 1000000
      prev_tx_freq_hz = tx_freq_hz

    # Turn on list mode for the LTE multi-evaluation analyzer
    self._add_scpi('CONF:LTE:MEAS:MEV:LIST ON', add_opc=True)
    self.is_list_mode_on = True
    self.list_mode_step_args = step_args

    # Check for any config errors
    sys_error_message = self.base.check_error()
    if sys_error_message:
      raise rf_error.SystemConfigError(sys_error_message)

    self.logger.info(
      'Successfully completed configuring LTE signal analyzer list mode.'
    )

  def list_mode_measurements_enable(self, step_index, step_args):
    """Configure measurements to run for list mode.

    Args:
      step_index:  List mode step index.
      step_args:  List mode step arguments for all steps.
    """
    segment_index = step_index + 1
    meas_length_us = int(step_args['tx_measure_length_us'][step_index])
    meas_length_slots = int(meas_length_us / 1000)
    meas_length_subframes = math.ceil(float(meas_length_slots) / 2.0)

    # Configure power measurement
    # CONFigure:LTE:MEAS<i>:MEValuation:LIST:SEGMent<no>:POWer
    # <PowerStatistics>, <PowerEnable>
    # Note, PowerStatistics is in units of sub-frames
    if step_args['measure_tx_power'][step_index]:
      meas_state = 'ON'
    else:
      meas_state = 'OFF'
    self._add_scpi(
      f'CONF:LTE:MEAS:MEV:LIST:SEGM{segment_index}:POW'
      f' {meas_length_subframes},{meas_state}'
    )
    # Configure modulation measurements
    # CONFigure:LTE:MEAS<i>:MEValuation:LIST:SEGMent<no>:MODulation
    # <ModStatistics>, <ModEnable>, <EVMenable>, <MagErrorEnable>,
    # <PhaseErrEnable>, <IBEenable>, <EqSpFlatEnable>, <ModScheme>
    # Note, statistical count is in units of slots
    mod_state = 'OFF'
    evm_state = 'OFF'
    ibe_state = 'OFF'
    esf_state = 'OFF'
    if step_args['measure_tx_evm'][step_index]:
      mod_state = 'ON'
      evm_state = 'ON'
    if step_args['measure_tx_frequency_error'][step_index]:
      mod_state = 'ON'
    if step_args['measure_tx_inband_emissions'][step_index]:
      mod_state = 'ON'
      ibe_state = 'ON'
    if step_args['measure_tx_evm_spectrum_flatness'][step_index]:
      mod_state = 'ON'
      esf_state = 'ON'
    if step_args['measure_tx_iq_origin_offset'][step_index]:
      mod_state = 'ON'
    modulation = self._modulation_to_cmd(step_args['tx_modulation'][step_index])
    self._add_scpi(
      f'CONF:LTE:MEAS:MEV:LIST:SEGM{segment_index}:MOD {meas_length_slots},'
      f'{mod_state},{evm_state},OFF,OFF,{ibe_state},{esf_state},{modulation}'
    )
    # Configure spectrum emission mask and occupied bandwidth measurements
    # CONFigure:LTE:MEAS<i>:MEValuation:LIST:SEGMent<no>:SEMask
    # <SEMstatistics>, <SEenable>, <OBWenable>, <SEMenable>
    # Note, statistical count is in units of slots
    sem_state = 'OFF'
    obw_state = 'OFF'
    if step_args['measure_tx_spectrum_emissions_mask'][step_index]:
      sem_state = 'ON'
    if step_args['measure_tx_occupied_bandwidth'][step_index]:
      sem_state = 'ON'  # SEM must be on to measure OBW
      obw_state = 'ON'
    self._add_scpi(
      f'CONF:LTE:MEAS:MEV:LIST:SEGM{segment_index}:SEM {meas_length_slots}'
      f',{sem_state},{obw_state},{sem_state}'
    )
    # Configure ACLR measurement
    # CONFigure:LTE:MEAS<i>:MEValuation:LIST:SEGMent<no>:ACLR
    # <ACLRstatistics>, <ACLRenable>, <UTRA1enable>, <UTRA2enable>,
    # <EUTRAenable>
    # Note, statistical count is in units of slots
    aclr_state = 'OFF'
    if step_args['measure_tx_aclr'][step_index]:
      aclr_state = 'ON'
    self._add_scpi(
      f'CONF:LTE:MEAS:MEV:LIST:SEGM{segment_index}:ACLR {meas_length_slots}'
      f',{aclr_state},{aclr_state},{aclr_state},{aclr_state}'
    )
    # If list mode debug on, enable power monitor in order to measure complete
    # step so capture analyzer can show complete list mode signal for debugging
    if self.is_list_mode_debug_on:
      self._add_scpi(f'CONF:LTE:MEAS:MEV:LIST:SEGM{segment_index}:PMON ON')

  def list_mode_fetch(self):
    """Fetch the results for the last list mode measurement that was executed.

    Returns:
      Ordered dictionary of results with the following format:
      {
        step_index_0: {meas_name_0: meas_value_0, … meas_name_n: meas_value_n},
        step_index_1: {meas_name_0: meas_value_0, … meas_name_n: meas_value_n},
         …
        step_index_n: {meas_name_0: meas_value_0, … meas_name_n: meas_value_n}
      }
      where meas_name is technology Measurement enum value as a string such as
      LteMeasurement enum for LTE measurements.  If a step has no results, then
      the driver should return None or an empty dictionary for that step.  If a
      measurement had an error, then the meas_value should contain the exception
      object that defines the error such as measurement over-range.  Below is an
      example from the RF test equipment to further explain this.
      {
        0: {'tx_power': 24.1, 'evm': 2.5},
        1: {},
        2: {'tx_power' 23.7, 'obw': 9.9, 'evm': 4.9},
        3: {'tx_power' RfEquipError object w/ over-range err code, 'obw': 9.5,
           'evm': 9.2},
        4: {}
      }
    """
    results = collections.OrderedDict()

    if self.is_list_mode_debug_on:
      timeout = 90000000 + self.list_mode_expected_time
    else:
      timeout = 10000000 + self.list_mode_expected_time
    self.wait_for_meas_completion(timeout=int(timeout / 1000))

    # Check for any errors
    overall_error, step_errors = self._list_mode_error_check(
      command='FETC:LTE:MEAS:MEV:LIST:SREL?'
    )
    self._list_mode_overall_error = overall_error
    self._list_mode_step_errors = step_errors

    lm_results = {}
    lm_results_cmds = {
      'measure_tx_power': {
        'power_dbm': 'FETC:LTE:MEAS:MEV:LIST:POW:TXP:AVER?',
      },
      'measure_tx_evm': {
        'evm_low_window_pct': 'FETC:LTE:MEAS:MEV:LIST:MOD:EVM:RMS:LOW:AVER?',
        # pylint: disable=line-too-long
        'evm_high_window_pct': 'FETC:LTE:MEAS:MEV:LIST:MOD:EVM:RMS:HIGH:AVER?',
        # pylint: disable=line-too-long
        'evm_pct': '',  # EVM is max between low/high window readings
      },
      'measure_tx_aclr': {
        'aclr_eutra_neg_dbc': 'FETC:LTE:MEAS:MEV:LIST:ACLR:EUTR:NEG:AVER?',
        'aclr_eutra_pos_dbc': 'FETC:LTE:MEAS:MEV:LIST:ACLR:EUTR:POS:AVER?',
        'aclr_utra1_neg_dbc': 'FETC:LTE:MEAS:MEV:LIST:ACLR:UTRA1:NEG:AVER?',
        'aclr_utra1_pos_dbc': 'FETC:LTE:MEAS:MEV:LIST:ACLR:UTRA1:POS:AVER?',
        'aclr_utra2_neg_dbc': 'FETC:LTE:MEAS:MEV:LIST:ACLR:UTRA2:NEG:AVER?',
        'aclr_utra2_pos_dbc': 'FETC:LTE:MEAS:MEV:LIST:ACLR:UTRA2:POS:AVER?',
      },
      'measure_tx_frequency_error': {
        'frequency_error_mhz': 'FETC:LTE:MEAS:MEV:LIST:MOD:FERR:AVER?',
      },
      'measure_tx_iq_origin_offset': {
        'iq_origin_offset_db': 'FETC:LTE:MEAS:MEV:LIST:MOD:IQOF:AVER?',
      },
      'measure_tx_evm_spectrum_flatness': {
        'spectrum_flatness_rp1_db': 'FETC:LTE:MEAS:MEV:LIST:ESFL:RIPPle1:AVER?',
        # pylint: disable=line-too-long
        'spectrum_flatness_rp2_db': 'FETC:LTE:MEAS:MEV:LIST:ESFL:RIPPle2:AVER?',
        # pylint: disable=line-too-long
        'spectrum_flatness_maxr1_minr2_db': 'FETC:LTE:MEAS:MEV:LIST:ESFL:DIFF1:AVER?',
        # pylint: disable=line-too-long
        'spectrum_flatness_maxr2_minr1_db': 'FETC:LTE:MEAS:MEV:LIST:ESFL:DIFF2:AVER?',
        # pylint: disable=line-too-long
      },
      'measure_tx_occupied_bandwidth': {
        'occupied_bandwidth_mhz': 'FETC:LTE:MEAS:MEV:LIST:SEM:OBW:AVER?',
      },
      'measure_tx_spectrum_emissions_mask': {
        'sem_pass_fail': 'FETC:LTE:MEAS:MEV:LIST:SEGM{}:SEM:AVER?',
      },
      'measure_tx_inband_emissions': {
        'inband_emissions_pass_fail': 'FETC:LTE:MEAS:MEV:LIST:SEGM{}:'
                                      'IEM:MARG:AVER?'
        # pylint: disable=line-too-long
      }
    }

    total_steps = len(self.list_mode_step_args['step_length_us'])
    for step_index in range(0, total_steps):
      step_results = collections.OrderedDict()
      segment_index = step_index + 1  # Indexing in CMP180
      step_error = None
      if step_errors and segment_index - 1 < len(step_errors):
        step_error = step_errors[segment_index - 1]

      # EVM measurement
      if self.list_mode_step_args['measure_tx_evm'][step_index]:
        step_results['evm_low_window_pct'] = self._parse_list_mode_results(
          step_index, 'evm_low_window_pct', lm_results,
          lm_results_cmds['measure_tx_evm'], step_errors
        )
        step_results['evm_high_window_pct'] = self._parse_list_mode_results(
          step_index, 'evm_high_window_pct', lm_results,
          lm_results_cmds['measure_tx_evm'], step_errors
        )
        if step_error is None:
          step_results['evm_pct'] = max(
            step_results['evm_low_window_pct'],
            step_results['evm_high_window_pct']
          )
        else:
          step_results['evm_pct'] = step_error

      meas_types = [
        'measure_tx_power', 'measure_tx_aclr', 'measure_tx_iq_origin_offset',
        'measure_tx_frequency_error', 'measure_tx_evm_spectrum_flatness',
        'measure_tx_occupied_bandwidth',
      ]
      for meas_type in meas_types:
        # Check if a measurement type is turned on, if so get results
        if self.list_mode_step_args[meas_type][step_index]:
          # Iterate all measurement parametrics for given measurement type
          for meas_name in lm_results_cmds[meas_type]:
            step_results[meas_name] = self._parse_list_mode_results(
              step_index, meas_name, lm_results, lm_results_cmds[meas_type],
              step_errors
            )
            if meas_name == 'occupied_bandwidth_mhz':
              if step_error is None:
                step_results[meas_name] = step_results[meas_name] / 1.0E+6
              else:
                step_results[meas_name] = step_error
            elif meas_name == 'frequency_error_mhz':
              if step_error is None:
                tx_freq_mhz = (
                  self.list_mode_step_args['tx_frequency_mhz'][step_index]
                )
                step_results['frequency_error_ppm'] = (
                    step_results[meas_name] / tx_freq_mhz
                )
              else:
                step_results['frequency_error_ppm'] = step_error

      # Inband emissions has to fetch results for each step
      if self.list_mode_step_args['measure_tx_inband_emissions'][step_index]:
        if step_error is None:
          results_resp = self.base.scpi_manager.query(
            lm_results_cmds['measure_tx_inband_emissions'][
              'inband_emissions_pass_fail'].format(segment_index)
          )
          ibe_results = results_resp.split(',')
          step_results['inband_emissions_pass_fail'] = (
            scpi_reading_to_float(ibe_results[3])
          )
        else:
          step_results['inband_emissions_pass_fail'] = step_error

      # SEM has to fetch results for each step
      if self.list_mode_step_args['measure_tx_spectrum_emissions_mask'][
        step_index]:  # pylint: disable=line-too-long
        if step_error is None:
          results_resp = self.base.scpi_manager.query(
            lm_results_cmds['measure_tx_spectrum_emissions_mask'][
              'sem_pass_fail'].format(segment_index)
          )
          sem_results = results_resp.split(',')
          step_results['sem_pass_fail'] = (
            scpi_reading_to_float(sem_results[3])
          )
        else:
          step_results['sem_pass_fail'] = step_error

      results[step_index] = step_results

    return results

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
