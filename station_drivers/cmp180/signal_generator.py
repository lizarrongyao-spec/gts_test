"""CMP180 signal generator module"""
import enum
import time
# from operator import index
from pathlib import Path
from typing import Union
from cte_test.common.equipment.base_rf.error import SystemConfigError
from cte_test.common.lib.toolkit.rf import defines as rf
from cte_test.common.lib.toolkit.timer import timer
from cte_test.common.equipment.rf.rns.cmw100 import TECHNOLOGY_TO_MEAS_MODULE
from cte_test.common.equipment.rf.rns.define import WaveformType
from station_drivers.cmp180.define import RfPort


class SignalGenerator:
  """class of CMP180 Signal generator module"""

  def __init__(self, equip):
    """Create and initialize equipment CMP180 signal generator module object.

    Args:
      equip:  CMP180 base equipment object.
    """
    self._base = equip
    self._is_list_mode_on: bool = False
    self._active_waveform = None
    self._active_onoff_state = None
    # self._active_rf_ports = {}
    self._waveform_cycles = None

  @property
  def is_list_mode_on(self):
    return self._is_list_mode_on

  @is_list_mode_on.setter
  def is_list_mode_on(self, value: bool):
    self._is_list_mode_on = value

  @property
  def logger(self):
    return self._base.logger

  @property
  def base(self):
    return self._base

  @property
  def is_waveform_playback_continuous(self) -> bool:
    """Flag indicating if ARB waveform playback is continuous or single."""
    return bool(self._waveform_cycles is None)

  def init(self) -> None:
    """Performs any required initialization before the SG function is used."""
    self.logger.info('Init GPRF SG module')
    self.reset()
    # Disable usage of all output of signal generator.
    self.disable_all_ports()
    # clear the external attenuation.
    self.set_external_attenuation(attenuation=0)
    self._add_scpi(add_opc=True)
    self.base.scpi_manager.run()
    sys_error_message = self.base.check_error()
    if sys_error_message:
      raise SystemConfigError(sys_error_message)
    self.logger.info('Completed initializing GPRF SG module.')

  def reset(self) -> None:
    """Perform the reset to RF signal generator."""
    self.clear_state_tracking()
    self._add_scpi("SYST:RESET 'GPRF Gen';*OPC?")

  def _add_scpi(self, command: str = '', add_opc: bool = False) -> None:
    """add the scpi command to scpi command manager.

    Args:
      command: scpi command to be sent to equipment.
      add_opc: if need to add opc command.
    """
    self.base.scpi_manager.add_command(command=command, add_opc=add_opc)

  def disable_all_ports(self) -> None:
    """Disable usage of all output of signal generator.

    Notes:
      For multi sub-instruments within one CMP180 box, you still want to
      disable all RF ports even if not used for this sub-instrument instance
      because the active RF ports are not used until you turn on the generator
      which only one sub-instrument can use at a time.  This ensures you are
      disabling RF ports not used for a given sub-instrument.
    """
    # self._active_rf_ports = {}
    # self._add_scpi('ROUTe:GPRF:MEAS:SPATh')
    # self._add_scpi(
    #     'CONFigure:GPRF:GEN:CMWS:USAGe:TX:ALL '
    #     'RA18,OFF,OFF,OFF,OFF,OFF,OFF,OFF,OFF'
    # )

  def set_waveform_type(self, waveform_type: WaveformType) -> None:
    """Configure the waveform type used in CMP180 signal generator.

    Args:
      waveform_type: waveform type, CW or ARB.
    """
    self._add_scpi(f'SOUR:GPRF:GEN:BBM {waveform_type.name}')

  def set_waveform(self, is_cw, waveform_file: str = '') -> None:
    """Configure the waveform used in CMP180 signal generator.

    Args:
      is_cw: is waveform type CW
      waveform_file: file path of waveform file.
    """
    if is_cw:
      self.set_waveform_type(waveform_type=WaveformType.CW)
    elif waveform_file != '':
      if waveform_file != self._active_waveform:
        self.set_waveform_type(waveform_type=WaveformType.ARB)
        self._add_scpi(f'SOUR:GPRF:GEN:ARB:FILE "{waveform_file}";*OPC?')
        self._active_waveform = waveform_file
    else:
      raise ValueError('Unknown waveform file.')

  def set_frequency(self, frequency_hz: int) -> None:
    """Configure frequency(Hz) used in CMP180 signal generator.

    Args:
      frequency_hz: frequency in Hz.
    """
    self._add_scpi(f'SOUR:GPRF:GEN:RFS:FREQ {frequency_hz};*OPC?')

  def set_external_attenuation(self, attenuation: float) -> None:
    """Configure the external attenuation used in CMP180 signal generator.

    Args:
      attenuation: attenuation in dB.
    """
    self._add_scpi(
      f'SOURce:GPRF:GEN:RFSettings:EATTenuation {attenuation}'
    )

  def set_power(self, power_dbm: float) -> None:
    """Configure the output power used in CMP180 signal generator.

    Args:
      power_dbm: power in DB output from SG.
    """
    self._add_scpi(f'SOURce:GPRF:GEN:RFSettings:LEVel {power_dbm}')

  def set_waveform_cycles(self, total_cycles):
    """Configure the signal output waveform total cycles to play.

    Args:
      total_cycles:  Total playback cycles of the waveform ARB file to run.
        Set to None for continuous playback.
    """
    if total_cycles is None:
      self._add_scpi('SOURce:GPRF:GEN:ARB:REPetition CONTinuous')
      self._waveform_cycles = None
    else:
      # Make sure RF signal generator is turned off since turning it on will be
      # used to trigger the ARB waveform playback
      self.turn_off()
      self._add_scpi('SOURce:GPRF:GEN:ARB:REPetition SINGle')
      self._add_scpi(f'SOURce:GPRF:GEN:ARB:CYCles {total_cycles}')
      self._waveform_cycles = total_cycles

  def turn_on(self) -> None:
    """Turn on the CMP180 RF signal generator."""
    if not self._active_onoff_state:
      self._add_scpi('SOURce:GPRF:GEN:STATe ON;*OPC?')
      self._active_onoff_state = True

  def turn_off(self) -> None:
    """Turn off the CMP180 RF signal generator."""
    self._active_onoff_state = False
    self._add_scpi('SOURce:GPRF:GEN:STATe OFF;*OPC?')

  def wait_for_waveform_playback_to_complete(
      self,
      timeout: Union[float, None] = None,
      except_on_error: bool = True,
  ):
    """Wait for ARB waveform signal to complete its playback cycles.

    This is only run if ARB waveform is NOT set to continuous playback.  Use
    set_waveform_cycles API to control waveform playback.

    Args:
      timeout:  Timeout in seconds.  Set to None or omit to use default timeout.
      except_on_error:  Raise exception if ARB waveform signal does not reach
        the playback cycles within the timeout.  If False, then will return
        True if playback reached the number of cycles within the timeout;
        otherwise, will return False if timed out.

    Returns:
      True if ARB waveform playback reached the end of its defined number of
      cycles to playback within the timeout; otherwise, will return False if
      timed out before reaching the playback cycles.  except_on_error must be
      False to will return a status value.
    """
    reached_cycles = False
    if self._waveform_cycles is None:
      return True
    if timeout is None:
      timeout = 30
    cycle_timer = timer.Timer(timeout=timeout)
    while not reached_cycles and not cycle_timer.expired:
      resp = self.base.scpi_manager.query('SOURce:GPRF:GEN:ARB:SCOunt?')
      fields = resp.split(',')
      current_cycles = int(fields[1])
      reached_cycles = bool(current_cycles >= self._waveform_cycles - 1)
      if not reached_cycles:
        time.sleep(0.100)
    if not reached_cycles and except_on_error:
      raise RuntimeError('Signal generator wait_for_signal_cycles timed out.')
    return reached_cycles

  def set_rf_ports(self, port: str) -> None:
    """Enable the rf ports used in the CMP180 RF signal generator.

    Warnings:
      Active RF ports that are not in the input ports list will be disabled.

    Args:
      port: RF port required to be turn on.
    """
    up_enable_list = []
    down_enable_list = []

    routing = None
    if isinstance(port, str):
      port = RfPort(port)

    if port.value.startswith('RF1.'):
      i = int(port.value.replace('RF1.', '')) - 1
      up_enable_list.append(i)
      routing = 'RF1.1-RF1.8'
    if port.value.startswith('RF2.'):
      i = int(port.value.replace('RF2.', '')) - 1
      down_enable_list.append(i)
      routing = 'RF2.1-RF2.8'

    self._add_scpi(f'ROUTe:GPRF:GEN:SPATh "{routing}"')
    up_enable_str = []
    down_enable_str = []

    for i in list(range(8)):
      if i in up_enable_list:
        up_enable_str.append('ON')
      else:
        up_enable_str.append('OFF')

      if i in down_enable_list:
        down_enable_str.append('ON')
      else:
        down_enable_str.append('OFF')

    if routing == 'RF1.1-RF1.8':
      port_str = ','.join(up_enable_str)
      self._add_scpi(f'CONFigure:GPRF:GEN:SPATh:USAGe {port_str}')
    else:
      port_str = ','.join(down_enable_str)
      self._add_scpi(f'CONFigure:GPRF:GEN:SPATh:USAGe {port_str}')

  def set_rf_port(self, rf_port: Union[RfPort, str]) -> None:
    """Configure the RF port routing used for output power

    Args:
      rf_port: rf port used in SG.
      enable: Ture/False to enable/disable the port.
    """

    if isinstance(rf_port, str):
      rf_port = RfPort(rf_port)

    if rf_port.value.startswith('RF1.'):
      select_port = int(rf_port.value.replace('RF1.', '')) - 1
      routing = 'RF1.1-RF1.8'
    else:
      select_port = int(rf_port.value.replace('RF2.', '')) - 1
      routing = 'RF2.1-RF2.8'
    self._add_scpi(f'ROUTe:GPRF:GEN:SPATh "{routing}"')

    enable_str = []
    for i in list(range(8)):
      if select_port == i:
        enable_str.append('ON')
      else:
        enable_str.append('OFF')

    port_str = ','.join(enable_str)
    self._add_scpi(f'CONFigure:GPRF:GEN:SPATh:USAGe {port_str}')

  def teardown(self) -> None:
    """Tear down the CMP180 RF signal generator."""
    self._active_waveform = None
    self.list_mode_disable()
    self.turn_off()

  def list_mode_config(
      self,
      step_args: dict,
      sync_rf_gen_rf_anz: bool,
      retrigger_on_freq: bool,
      timeout: Union[float, int],
  ):
    """Configure list mode steps.

    Args:
      step_args:  Dictionary of the signal generator list mode arguments for
        each step.
      sync_rf_gen_rf_anz:  Set to True to run the RF signal generator and RF
        signal analyzer in sync if supported by the RF test equipment.
        Otherwise, if False, both the generator and analyzer will run each step
        based on the defined time interval for each step, but both can be
        re-synchronzied with trigger steps by setting retrigger_on_freq to True.
      retrigger_on_freq:  Set to True if the list mode will need to re-trigger
        on any frequency change.  The trigger event source will always be the
        uplink signal.
      timeout:  Timeout in seconds for each trigger step.
   """
    self.logger.info('Configuring GPRF signal generator list mode...')

    # Set RF gen list mode off while configuring; it will be turned on during
    # the list_mode_start API
    self._add_scpi('SOURce:GPRF:GEN:SEQuencer:STATe OFF', add_opc=True)
    # Clear all RF gen list mode (sequence) entries
    self._add_scpi('SOURce:GPRF:GEN:SEQuencer:LIST:ENTRy:CALL')
    # Set to run the RF gen list mode continuous
    self._add_scpi('SOURce:GPRF:GEN:SEQuencer:REPetition CONTinuous')
    # Set so RF ports can be configured for each list mode step
    self._add_scpi('SOUR:GPRF:GEN:SEQ:RFS:CMWS:CSET LIST')

    self.create_arb_file_pool(step_args['rx_waveform'])

    total_steps = len(step_args['rx_frequency_mhz'])
    self._add_scpi(f'SOURce:GPRF:GEN:SEQuencer:LIST:CREate {total_steps}')

    # Set RF generator frequency in Hz for all steps
    freqs_hz = []
    for step_index in range(0, total_steps):
      freq_mhz = step_args['rx_frequency_mhz'][step_index]
      if not freq_mhz:
        technology = step_args['technology'][step_index]
        freq_mhz = rf.get_carrier_center_frequency(
          technology=technology,
          channel=int(step_args['rx_channel'][step_index]),
          band=int(step_args['band'][step_index]),
          is_uplink=False,
        )
        step_args['rx_frequency_mhz'][step_index] = freq_mhz
      freq_hz = int(float(freq_mhz) * 1E6)
      freqs_hz.append(str(freq_hz))
    freq_list = ','.join(freqs_hz)
    self._add_scpi(f'SOURce:GPRF:GEN:SEQuencer:LIST:FREQuency:ALL {freq_list}')

    # Set RF gen output power level in dBm for all steps
    pwr_list = ','.join([str(x) for x in step_args['rx_power_dbm']])
    self._add_scpi(f'SOURce:GPRF:GEN:SEQuencer:LIST:LRMS:ALL {pwr_list}')

    # Set RF gen step time for all steps
    time_list = ','.join(
      [str(float(x) / 1E6) for x in step_args['step_length_us']]
    )
    self._add_scpi(f'SOURce:GPRF:GEN:SEQuencer:LIST:DTIMe:ALL {time_list}')

    # Set RF gen waveform signal for all steps
    signal_list = []
    prev_waveform = None
    for waveform in step_args['rx_waveform']:
      if waveform in ['CW', 'OFF']:
        signal_list.append(f'"{waveform}"')
      elif prev_waveform and waveform == prev_waveform:
        signal_list.append('"CONTINUE"')
      else:  # New ARB waveform for this step
        waveform_name = waveform.replace('\\', '/')
        waveform_name = Path(waveform_name).name
        signal_list.append(f'"{waveform_name}"')
      prev_waveform = waveform
    signal_list = ','.join(signal_list)
    self._add_scpi(f'SOURce:GPRF:GEN:SEQuencer:LIST:SIGNal:ALL {signal_list}')

    # Set digital gain for all steps
    dgain_list = ','.join(['0'] * total_steps)
    self._add_scpi(f'SOURce:GPRF:GEN:SEQuencer:LIST:DGAin:ALL {dgain_list}')

    # Set triggers
    measure_sync_technology = step_args['measure_sync_technology'][0]
    meas_module = TECHNOLOGY_TO_MEAS_MODULE[measure_sync_technology]
    # Set trigger timeout (sec)
    self._add_scpi(f'TRIGger:GPRF:GEN:SEQuencer:TOUT {float(timeout)}')
    # Set the trigger source
    self._add_scpi(
      f'TRIGger:GPRF:GEN:SEQuencer:ISTRigger:SOURce "{meas_module}"'
    )
    self._add_scpi(
      f'TRIGger:GPRF:GEN:SEQuencer:ISMeas:SOURce "{meas_module}"'
    )
    prev_freq = step_args['rx_frequency_mhz'][0]
    if meas_module == 'No Connection':
      # If no measure module, then no start trigger is used
      trigger_list = ['DTIMe']
    else:
      # Always have trigger on 1st step if measure module used also in list mode
      trigger_list = ['TRIGger']
    for step_index in range(1, total_steps):
      freq = step_args['rx_frequency_mhz'][step_index]
      if freq != prev_freq and retrigger_on_freq:
        trigger_list.append('TRIGger')
      elif sync_rf_gen_rf_anz:
        trigger_list.append('MEASurement')
      else:
        trigger_list.append('DTIMe')
      prev_freq = freq
    trigger_list = ','.join(trigger_list)
    self._add_scpi(
      f'SOURce:GPRF:GEN:SEQuencer:LIST:LINCrement:ALL {trigger_list}'
    )

    # Defines a condition that must be fulfilled before the sequencer executes
    # the transition to the next list entry.  Always set to no extra condition
    trans_list = ','.join(['IMMEDIATE'] * total_steps)
    self._add_scpi(
      f'SOURce:GPRF:GEN:SEQuencer:LIST:ITRansition:ALL {trans_list}'
    )

    # Set RF ports for all steps
    for step_index in range(0, total_steps):
      ports_enabled = step_args['rx_rf_ports'][step_index]
      port_list = ['OFF'] * 8
      for port in ports_enabled:
        if isinstance(port, enum.Enum):
          port = port.name
        port_index = int(port[-1]) - 1
        port_list[port_index] = 'ON'
      port_list = ','.join(port_list)
      self._add_scpi(
        f'SOURce:GPRF:GEN:SEQ:LIST:CMWS:USAGe:TX {step_index}, {port_list}'
      )

    # Check for any config errors
    sys_error_message = self.base.check_error()
    if sys_error_message:
      raise SystemConfigError(sys_error_message)

    self._add_scpi('SOURce:GPRF:GEN:SEQuencer:STATe ON', add_opc=True)
    self.is_list_mode_on = True

    self.logger.info(
      'Successfully completed configuring GPRF signal generator list mode.'
    )

  def create_arb_file_pool(self, waveforms):
    """Create ARB file pool for signal generator list mode.

    Args:
      waveforms:  List of waveforms for each list mode step.
    """
    self._add_scpi('SOURce:GPRF:GEN:SEQuencer:APOol:CLEar')
    arb_files = {}
    for waveform in waveforms:
      if waveform not in ['CW', 'OFF'] and waveform not in arb_files:
        arb_files[waveform] = True
        self._add_scpi(f'SOURce:GPRF:GEN:SEQuencer:APOol:FILE "{waveform}"')

    self._add_scpi('SOURce:GPRF:GEN:SEQuencer:APOol:DOWNload')

  def list_mode_disable(self):
    """Disable list mode measurement.
    """
    self.is_list_mode_on = False
    self._add_scpi('SOURce:GPRF:GEN:SEQuencer:STATe OFF')

  def clear_state_tracking(self):
    """Clear state tracking for RF signal generator."""
    self._active_waveform = None
    self._active_onoff_state = False
    # self._active_rf_ports = {
    #     port: 'ON' for port in self.base.rf_ports_available
    # }
    self._waveform_cycles = None
