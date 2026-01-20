"""Test phase method argument parser for WCDMA tests."""
from typing import Dict
import os
from cte_test.common.lib.toolkit.rf import defines as rf
from cte_test.common.lib.toolkit.rf.wcdma import defines as wcdma
from station_build_lib import rf_builder
from station_build_lib.parser import cellular_arg_parser


class WcdmaVerifyArgs(cellular_arg_parser.CellularVerifyArgs):
  """WCDMA verify test arguments.
  """

  def __init__(self, args: Dict[str, str], **kwargs):
    super().__init__(args, **kwargs)
    self.technology = rf.Technology.WCDMA
    self.get_channel_number()
    self.dl_channel, self.ul_channel = wcdma.get_arfcn_info(
      self.band, self.channel
    )
    self.dl_frequency, self.ul_frequency = wcdma.arfcn_to_freq(
      self.band, self.channel
    )
    self.dl_frequency_offset = None
    self.tx_measurements = cellular_arg_parser.get_measurements_to_test(
      rf.RfDirection.UPLINK, args, wcdma.TxMeasurementType
    )
    self.rx_measurements = cellular_arg_parser.get_measurements_to_test(
      rf.RfDirection.DOWNLINK, args, wcdma.RxMeasurementType
    )
    self.band_range = rf.get_band_range_name(
      technology=self.technology, band=self.band
    )
    self.rx_measurements_using_equip = args.get(
      'rx_measurements_using_equip', None
    )

    # Determine channel range within the band (low, mid, high)
    if self.is_tx_being_measured:
      rf_direction = rf.RfDirection.UPLINK
      channel = self.ul_channel
    else:
      rf_direction = rf.RfDirection.DOWNLINK
      channel = self.dl_channel
    self.channel_range = rf.get_band_channel_range_name(
      technology=self.technology,
      band=self.band,
      channel=channel,
      rf_direction=rf_direction
    )

  @property
  def band_prefix(self):
    """Prefix in the band name such as B for WCDMA (example B5)."""
    return 'B'

  @property
  def expected_tx_power_dbm(self):
    """Expected Tx power in dBm - used for RF test equipment.

    Returns:
      Expected Tx power in dBm.
    """
    if self.tx_power_dbm == rf.PowerLevel.MAX:
      return 25
    elif self.tx_power_dbm == rf.PowerLevel.MIN:
      return -50
    return round(float(self.tx_power_dbm), 1)

  def get_channel_number(self):
    """Get channel ARFCN based on test case configuration.

    Only looks up channel number if channel is defined as L, M or H that
    represents low channel, mid channel and high channel, respectively.

    Returns:
      Downlink ARFCN.
    """
    if self.rf_channel_map and not str(self.channel).isdigit():
      tech_chs = (
        self.rf_channel_map['RF_TEST_CHANNELS'][self.technology.name]
      )
      band_chs = tech_chs[self.band_name]
      self.channel = int(band_chs[self.channel])
    else:
      self.channel = int(self.channel)

  def build_phase_name(self):
    """Build test phase name using CTE common format.

    Examples:
      tx: WCDMA_M-B1_LCH9612_PRX_TX_TXP23.0_tx_quality
      rx: WCDMA_M-B1_LCH9612_PRX_DRX_RXP-104.0_rx_quality

    Returns:
      Test phase name.
    """
    if self.is_tx_being_measured and self.is_rx_being_measured:
      postfix = f'TX_TXP{self.tx_power_dbm}_quality'
      direction = 'ul'
    elif self.is_tx_being_measured:
      postfix = f'TX_TXP{self.tx_power_dbm}_tx_quality'
      direction = 'ul'
    elif self.is_rx_being_measured:
      postfix = f'RXP{self.rx_power_dbm}_rx_quality'
      direction = 'dl'
    else:
      raise ValueError(
        f'No Rx or Tx measurements are enabled for test phase with arguments'
        f' of {self.__dict__}'
      )

    if self.rx_rf_paths:
      rx_rf_paths_name = '_' + self.rx_rf_paths.replace(',', '_')
    else:
      rx_rf_paths_name = ''
    phase_name = (
      f'{rf.Technology.WCDMA.name}'
      f'_{self.band_range.value[0]}-{self.band_prefix}{self.band}'
      f'_{self.channel_range.value}'
      f'{self.channel_or_frequency_in_phase_meas_name(direction=direction)}'
      f'{rx_rf_paths_name}'
      f'_{postfix}'
    )

    phase_name = self.insert_sku_into_name(phase_name)

    return phase_name

  def build_tx_measurement_full_names(self):
    """Build Tx measurement full name.

    Returns:
      List of measurements full name and short name.
    """
    meas_info_list = []
    for meas_name in self.tx_measurement_names:
      full_meas_name = self.build_tx_measurement_full_name(meas_name)
      meas_info = {
        'key_name': meas_name,
        'full_name': full_meas_name,
      }
      meas_info_list.append(meas_info)
    return meas_info_list

  def build_tx_measurement_full_name(self, meas_name):
    """Build Tx measurement full name using CTE common format.

    Examples:
      WCDMA_M-B1_LCH9612_TX_Ant2_TxPMAX_tx_power_dbm

    Args:
      meas_name:  Measurement short name to build full name for.

    Returns:
      Measurement full name.
    """
    name = (
      f'{self.technology.name}'
      f'_{self.band_range.value[0]}-{self.band_prefix}{self.band}'
      f'_{self.channel_range.value}'
      f'{self.channel_or_frequency_in_phase_meas_name(direction="ul")}'
      f'_TX_{self.tx_ant}'
      f'_TXP{self.tx_power_dbm}'
      f'_{meas_name}'
    )

    name = self.insert_sku_into_name(name)

    return name

  def build_rx_measurement_full_names(self):
    """Build Rx measurement full name.

    Returns:
      List of measurements full name and short name.
    """
    meas_info_list = []
    for rx_rf_path in self.rx_rf_paths.split(','):
      rx_antenna = rf_builder.rf_connector_map_manager.query(
        queried_value='antenna_connector',
        technology=self.technology.name,
        band=self.band_name,
        channel=self.channel_range.value,
        antenna_connector=(
          self.drx_ant if rx_rf_path == 'DRX' else self.prx_ant
        )
      )
      for meas_name in self.rx_measurement_names:
        full_meas_name = self.build_rx_measurement_full_name(
          meas_name=meas_name, rx_rf_path=rx_rf_path, rx_antenna=rx_antenna
        )
        meas_info = {
          'key_name': f'{rx_rf_path}_{meas_name}',
          'full_name': full_meas_name,
        }
        meas_info_list.append(meas_info)
    return meas_info_list

  def build_rx_measurement_full_name(
      self, meas_name, rx_rf_path, rx_antenna
  ):
    """Build Rx measurement full name using CTE common format.

    Examples:
      WCDMA_M-B1_LCH9612_PRX_Ant2_RXP-65.0_rx_power_dbm

    Args:
      meas_name:  Measurement short name to build full name for.
      rx_rf_path:  Rx RF path name.
      rx_antenna:  Rx antenna.

    Returns:
      Measurement full name.
    """
    full_meas_name = (
      f'{self.technology.name}'
      f'_{self.band_range.value[0]}-{self.band_prefix}{self.band}'
      f'_{self.channel_range.value}'
      f'{self.channel_or_frequency_in_phase_meas_name(direction="dl")}'
      f'_{rx_rf_path}_{rx_antenna}'
      f'_RXP{self.rx_power_dbm}'
      f'_{meas_name}'
    )

    full_meas_name = self.insert_sku_into_name(full_meas_name)

    return full_meas_name

  @property
  def dl_waveform_info(self):
    """Get the DL waveform info required for this set of arguments.

    Downlink waveform info such as ARB waveform file path and any frequency
    offset is retrieved from RF equipment config yaml file.

    Returns:
      Dictionary of the waveform file path and any frequency offset to apply.
      Example:
        {
            'file_path': 'C:/CMW100_WV/SMU_NodeB_Ant0_FRC_10MHz_LMT.wv',
            'freq_offset_hz': 0
        }
    """
    # pylint: disable=unsubscriptable-object
    if self.test_data is None:
      raise ValueError('WCDMA dl_waveform_info error:  test_data must be set.')

    wf_config_all = rf_builder.rf_equip_config_dict[
      self.technology.name]['waveform']

    wf_using = wf_config_all['using']
    wf_config_chipset = wf_config_all.get(wf_using, None)
    if wf_config_chipset is None:
      raise ValueError(
        f'Cannot find WCDMA waveform using of \'{wf_using}\' in the RF'
        f' equipment config file.'
      )
    wf_dir_path = wf_config_chipset['dir_path']
    if self.rx_waveform == 'CW':
      wf_key = self.rx_waveform
    else:
      if self.tx_power_dbm == rf.PowerLevel.MAX:
        wf_key = 'MAX'
      elif self.tx_power_dbm == rf.PowerLevel.MIN:
        wf_key = 'MIN'
      else:
        wf_key = 'Default'
    wf_info = wf_config_chipset.get(wf_key, None)
    if wf_info is None:
      wf_info = wf_config_chipset['Default']
    wf_file_name = wf_info['file']
    wf_freq_offset_hz = wf_info.get('frequency_offset_hz', 0)
    if wf_file_name.upper() == 'NONE':
      wf_file_path = None
    else:
      wf_file_path = os.path.join(os.path.normpath(wf_dir_path), wf_file_name)
    return {'file_path': wf_file_path, 'freq_offset_hz': wf_freq_offset_hz}

  @property
  def trigger_source(self):
    """Get the required trigger source for the RF test equipment.
    """
    if self.rx_sync == rf.RxSync.NO:
      trigger_source = 'Free Run (Fast Sync)'  # 'IF Power'
    else:
      trigger_source = 'GPRF Gen1: Waveform Marker 4'
    return trigger_source

  @property
  def scrambling_code(self):
    """Get the WCDMA scrambling code from the RF equipment config file."""
    if self.test_data is None:
      raise ValueError('WCDMA scrambling_code error:  test_data must be set.')
    wcdma_config = self.test_data.state['rf_equip_config'][self.technology.name]
    return str(wcdma_config['scrambling_code'])


wcdma_meas_short_name_translator = {
  'tx_power_dbm': 'tx_power',
  'tx_evm_pct': 'evm',
  'tx_inband_emissions_pass_fail': 'inband_ems',
  'tx_occupied_bandwidth_mhz': 'obw',
  'tx_sem_pass_fail': 'sem',
  'tx_frequency_error_mhz': 'tx_freq_err',
  'tx_aclr_utra2_pos_dbc': 'aclr_utra2_pos',
  'tx_aclr_utra1_pos_dbc': 'aclr_utra1_pos',
  'tx_aclr_utra1_neg_dbc': 'aclr_utra1_neg',
  'tx_aclr_utra2_neg_dbc': 'aclr_utra2_neg',
  'tx_iq_origin_offset_db': 'iq_origin_offset',
  'rx_power_dbm': 'rx_power',
  'rx_rsrp_dbm': 'rx_rsrp',
  'rx_estimated_sensitivity_level_dbm': 'rx_estimated_sensitivity',
  'rx_sensitivity_level_dbm': 'rx_sensitivity_level',
  'rx_frequency_error_mhz': 'rx_freq_err',
  'rx_ber_pct': 'rx_ber',
}
