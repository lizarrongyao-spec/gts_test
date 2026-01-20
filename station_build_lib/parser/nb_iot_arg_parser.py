"""Test phase method argument parser for NB-IoT tests."""
import os
from typing import Dict

from cte_test.common.lib.toolkit.rf import defines as rf
from cte_test.common.lib.toolkit.rf.lte import defines as lte
from cte_test.common.lib.toolkit.rf.nr5g_sub6 import defines as nr5g_sub6
from cte_test.common.lib.toolkit.rf.nb_iot import defines as nb_iot
from station_build_lib import rf_builder
from station_build_lib.parser import cellular_arg_parser
from utilities.toolkits import mhz_to_hz

# List mode
list_mode_meas_info = {}


class NbIoTVerifyArgs(cellular_arg_parser.CellularVerifyArgs):
  """NB-IoT verify test arguments.
  """

  def __init__(self, args: Dict[str, str], **kwargs):
    super().__init__(args, **kwargs)
    self.technology = rf.Technology.NB_IOT
    self.using_lte_setting = self.band in [23]
    if self.using_lte_setting:
      self.get_channel_number()
      _, self.dl_channel, self.ul_channel = lte.get_earfcn_info(self.channel)
      _, self.dl_frequency_mhz, self.ul_frequency_mhz = lte.earfcn_to_freq(
        self.channel)
    else:
      bandwidth = nr5g_sub6.Bandwidth.BW_10MHZ
      self.tx_bandwidth = bandwidth
      self.rx_bandwidth = bandwidth
      self.get_channel_number()
      _, self.dl_channel, self.ul_channel = nr5g_sub6.get_earfcn_info(
        self.band, self.channel, bandwidth, bandwidth
      )
      _, self.dl_frequency_mhz, self.ul_frequency_mhz = (
        nr5g_sub6.earfcn_to_freq(
          self.band, self.channel, bandwidth, bandwidth
        ))
    self.dl_frequency_hz = mhz_to_hz(self.dl_frequency_mhz)
    self.ul_frequency_hz = mhz_to_hz(self.ul_frequency_mhz)
    self.dl_frequency_khz = int(self.dl_frequency_hz / 1E3)
    self.ul_frequency_khz = int(self.ul_frequency_hz / 1E3)
    self.tx_subcarrier_spacing = float(
      args.get('tx_subcarrier_spacing', '15.0')
    )
    self.tx_subcarrier_indication = int(
      args.get('tx_subcarrier_indication', '0')
    )
    self.tx_mcs = int(args.get('tx_mcs', '3'))
    self.cell_id = int(args.get('cell_id', '0'))
    self.dummy_crc_num = int(args.get('dummy_crc_num', '10'))
    self.rnti = int(args.get('rnti', '1'))
    self.tx_tas_state = int(args.get('tx_tas_state', '0'))
    self.rx_tas_state = int(args.get('rx_tas_state', '2'))
    self.ber_blocks = int(args.get('ber_blocks', '100'))
    self.meas_delay_ms = int(args.get('meas_delay_ms', '0'))
    self.external_attenuation = int(args.get('external_attenuation', 40))
    self.tx_measurements = cellular_arg_parser.get_measurements_to_test(
      rf.RfDirection.UPLINK, args, nb_iot.TxMeasurementType
    )
    self.rx_measurements = cellular_arg_parser.get_measurements_to_test(
      rf.RfDirection.DOWNLINK, args, nb_iot.RxMeasurementType
    )
    technology = rf.Technology.LTE \
      if self.using_lte_setting else rf.Technology.NR5G_SUB6
    self.band_range = rf.get_band_range_name(
      technology=technology, band=self.band
    )
    # Determine channel range within the band (low, mid, high)
    if self.is_tx_being_measured:
      rf_direction = rf.RfDirection.UPLINK
      channel = self.ul_channel
    else:
      rf_direction = rf.RfDirection.DOWNLINK
      channel = self.dl_channel
    self.channel_range = rf.get_band_channel_range_name(
      technology=technology,
      band=self.band,
      channel=channel,
      rf_direction=rf_direction
    )
    if not self.using_lte_setting:
      if self.band == 256:
        self.ul_channel = 261844 + int(
          (self.ul_frequency_hz - 1980000000) / 1E5)
        self.dl_channel = 229076 + int(
          (self.dl_frequency_hz - 2170000000) / 1E5)
      elif self.band == 255:
        self.ul_channel = 261504 + int(
          (self.ul_frequency_hz - 1626500000) / 1E5)
        self.dl_channel = 228736 + int(
          (self.dl_frequency_hz - 1525000000) / 1E5)

  @property
  def band_prefix(self):
    """Prefix in the band name such as B for LTE (example B5)."""
    return 'B' if self.using_lte_setting else 'n'

  @property
  def expected_tx_power_dbm(self):
    """Expected Tx power in dBm - used for RF test equipment.

    Returns:
      Expected Tx power in dBm.
    """
    if self.tx_power_dbm == rf.PowerLevel.MAX:
      return 25.3
    elif self.tx_power_dbm == rf.PowerLevel.MIN:
      return -50.0
    return round(float(self.tx_power_dbm), 3)

  def get_channel_number(self):
    """Get channel E-ARFCN based on test case configuration.

    Only looks up channel number if channel is defined as L, M or H that
    represents low channel, mid channel and high channel, respectively or if
    self.rf_channel_map is not defined, will calculate the channel number.

    If numeric channel number (E-ARFCN) is defined, then it will calculate the
    channel range it falls in within the band.
    """
    technology = rf.Technology.LTE \
      if self.using_lte_setting else rf.Technology.NR5G_SUB6
    if self.rf_channel_map and not str(self.channel).isdigit():
      tech_chs = (
        self.rf_channel_map['RF_TEST_CHANNELS'][technology.name]
      )
      if technology == rf.Technology.LTE:
        self.channel = int(tech_chs[self.band_name][self.channel])
      else:
        self.channel = int(tech_chs[self.band_name]['10MHz'][self.channel])
    else:
      self.channel = int(self.channel)

  def build_phase_name(self):
    """Build test phase name.

    Examples:
      tx: NTN_M-B23_HCH25650_TX_SC3.750_QPSK_TXP25.5_tx_quality
      rx: NTN_M-B23_MCH7600_PRX_DRX_RXP-74.0_rx_quality

    Returns:
      Test phase name.
    """
    if self.is_tx_being_measured:
      postfix = (
        f'_TX{"TAS" if self.tx_tas_state else ""}'
        f'_SC{self.tx_subcarrier_spacing:.3f}'
        f'_{"BPSK" if self.tx_mcs < 2 else "QPSK"}'
        f'_TXP{self.tx_power_dbm}_tx_quality'
      )
      direction = 'ul'
    elif self.is_rx_being_measured:
      rx_rf_paths_name = self.rx_rf_paths.replace(',', '_')
      postfix = f'_{rx_rf_paths_name}_RXP{self.rx_power_dbm}_rx_quality'
      direction = 'dl'
    else:
      raise ValueError(
        f'No Rx or Tx measurements are enabled for test phase with arguments'
        f' of {self.__dict__}'
      )

    phase_name = (
      f'NTN_{self.band_range.value[0]}-{self.band_prefix}{self.band}'
      f'_{self.channel_range.value}'
      f'{self.channel_or_frequency_in_phase_meas_name(direction=direction)}'
      f'{postfix}'
    )

    phase_name = self.insert_sku_into_name(phase_name)

    return phase_name

  def build_tx_measurement_full_names(self, is_list_mode: bool = False):
    """Build Tx measurement full name.

    Returns:
      List of measurements full name and short name.
    """
    meas_info_list = []
    for meas_name in self.tx_measurement_names:
      full_meas_name = self.build_tx_measurement_full_name(meas_name)
      meas_info = {
        'key_name': meas_name if not is_list_mode else full_meas_name,
        'full_name': full_meas_name,
      }
      meas_info_list.append(meas_info)
    return meas_info_list

  def build_tx_measurement_full_name(self, meas_name):
    """Build Tx measurement full name.

    Examples:
      NTN_M-B23_HCH25650_TX_Ant1_SC3.750_QPSK_TXP25.5_tx_power_dbm

    Args:
      meas_name:  Measurement short name to build full name for.

    Returns:
      Measurement full name.
    """
    name = (
      f'NTN_{self.band_range.value[0]}-{self.band_prefix}{self.band}'
      f'_{self.channel_range.value}'
      f'{self.channel_or_frequency_in_phase_meas_name(direction="ul")}'
      f'_TX{"TAS" if self.tx_tas_state else ""}_{self.tx_ant}'
      f'_SC{self.tx_subcarrier_spacing:.3f}'
      f'_{"BPSK" if self.tx_mcs < 2 else "QPSK"}'
      f'_TXP{self.tx_power_dbm}'
      f'_{meas_name}'
    )

    name = self.insert_sku_into_name(name)

    return name

  def build_rx_measurement_full_names(self, is_list_mode: bool = False):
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
          meas_name=meas_name,
          rx_rf_path=rx_rf_path,
          rx_antenna=rx_antenna
        )
        key_name = (
          f'{rx_rf_path}_{meas_name}' if not is_list_mode else full_meas_name
        )
        meas_info = {
          'key_name': key_name,
          'full_name': full_meas_name,
        }
        meas_info_list.append(meas_info)
    return meas_info_list

  def build_rx_measurement_full_name(self, meas_name, rx_rf_path, rx_antenna):
    """Build Rx measurement full name.

    Examples:
      NTN_M-B23_MCH7600_PRX_Ant1_RXP-74.0_rx_power_dbm
      NTN_M-B23_MCH7600_DRX_Ant5_RXP-74.0_rx_ber_pct

    Args:
      meas_name:  Measurement short name to build full name for.
      rx_rf_path:  Rx RF path name.
      rx_antenna:  Rx antenna.

    Returns:
      Measurement full name.
    """
    full_meas_name = (
      f'NTN_{self.band_range.value[0]}-{self.band_prefix}{self.band}'
      f'_{self.channel_range.value}'
      f'{self.channel_or_frequency_in_phase_meas_name(direction="dl")}'
      f'_{rx_rf_path}_{rx_antenna}'
      f'_RXP{self.rx_power_dbm}_{meas_name}'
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
            'file_path': 'C:/CMW100_WV/MTK_NBIOT_NSFT.wv',
            'freq_offset_hz': 0
        }
    """
    if self.test_data is None:
      raise ValueError('NB_IOT dl_waveform_info error:  test_data must be set.')

    wf_config_all = rf_builder.rf_equip_config_dict[
      self.technology.name]['waveform']

    wf_using = wf_config_all['using']
    wf_config_chipset = wf_config_all.get(wf_using, None)
    if wf_config_chipset is None:
      raise ValueError(
        f'Cannot find NB_IOT waveform using of \'{wf_using}\' in the RF'
        f' equipment config file.'
      )
    wf_dir_path = wf_config_chipset['dir_path']
    if self.rx_waveform == 'CW':
      wf_key = self.rx_waveform
    else:
      wf_key = 'Default'
    wf_info = wf_config_chipset.get(wf_key, None)
    if wf_info is None:
      wf_info = wf_config_chipset['CW']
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
    return 'IF Power'

  @staticmethod
  def get_list_mode_meas_info(key: str) -> list:
    return list_mode_meas_info[key]

  @staticmethod
  def set_list_mode_meas_info(
      key: str,
      values: list
  ):
    if key in list_mode_meas_info:
      list_mode_meas_info[key] = []
    else:
      list_mode_meas_info.setdefault(key, [])
    list_mode_meas_info[key] = values
