"""Test phase method argument parser for NR5G SUB6 tests."""
from typing import Dict
import os
from cte_test.common.lib.toolkit.rf import defines as rf
from cte_test.common.lib.toolkit.rf.nr5g_sub6 import defines as nr5g_sub6
from station_build_lib import rf_builder
from station_build_lib.parser import cellular_arg_parser
from utilities.toolkits import mhz_to_hz


class Nr5gSub6VerifyArgs(cellular_arg_parser.CellularVerifyArgs):
  """NR5G SUB6 verify test arguments."""

  def __init__(self, args: Dict[str, str], **kwargs):
    super().__init__(args, **kwargs)
    ch_range = {'L': rf.ChannelRange.LOW,
                'M': rf.ChannelRange.MID,
                'H': rf.ChannelRange.HIGH}
    self.technology = rf.Technology.NR5G_SUB6
    self.rx_bandwidth = nr5g_sub6.Bandwidth[f"BW_{args['rx_bandwidth']}MHZ"]
    self.tx_bandwidth = nr5g_sub6.Bandwidth[f"BW_{args['tx_bandwidth']}MHZ"]
    self.tx_modulation = nr5g_sub6.Modulation[f"MOD_{args['tx_modulation']}"]
    self.tx_waveform = nr5g_sub6.Waveform[args['tx_waveform']]
    self.tx_subcarrier_spacing = nr5g_sub6.SubcarrierSpacing[
      f"SC_{args['tx_subcarrier_spacing']}KHZ"
    ]
    self.cid = int(args['cid'])
    self.tx_rb_pos = int(args['tx_rb_pos'])
    self.tx_rb_num = int(args['tx_rb_num'])
    self.tx_route = args.get('tx_vid', None)
    self.rx_route = args.get('rx_vid', None)
    self.rx_meas_count = int(args.get('rx_meas_count', '1'))
    self.rx_ber_blocks = int(args.get('rx_ber_blocks', '100'))
    self.tx_burst_mode = int(args.get('tx_burst_mode', '0'))
    self.meas_delay_ms = int(args.get('meas_delay_ms', '0'))
    self.mpr = round(float(args.get('mpr', 0)), 3)
    self.tx_tas_state = args.get('tx_tas_state', None)
    self.rx_tas_state = args.get('rx_tas_state', None)
    self.power_class = args.get('power_class', 'PC3')
    self.external_attenuation = int(args.get('external_attenuation', 40))
    self.txp_with_offset = round(float(self.tx_power_dbm) - self.mpr, 3)
    if isinstance(self.channel, str):
      self.channel_range = ch_range[self.channel[:1]]
    self.get_channel_number()
    _, self.dl_channel, self.ul_channel = nr5g_sub6.get_earfcn_info(
      self.band, self.channel, self.rx_bandwidth, self.tx_bandwidth
    )
    _, self.dl_frequency_mhz, self.ul_frequency_mhz = nr5g_sub6.earfcn_to_freq(
      self.band, self.channel, self.rx_bandwidth, self.tx_bandwidth
    )
    self.dl_frequency_hz = mhz_to_hz(self.dl_frequency_mhz)
    self.ul_frequency_hz = mhz_to_hz(self.ul_frequency_mhz)
    self.dl_frequency_khz = int(self.dl_frequency_hz / 1E3)
    self.ul_frequency_khz = int(self.ul_frequency_hz / 1E3)

    self.tx_measurements = cellular_arg_parser.get_measurements_to_test(
      rf.RfDirection.UPLINK, args, nr5g_sub6.TxMeasurementType
    )
    self.tx_measurements_using_dut = (
      cellular_arg_parser.get_measurements_to_test(
        rf_direction=rf.RfDirection.UPLINK,
        args=args,
        measurement_type_enum=nr5g_sub6.TxMeasurementType,
        field_name='measurements_using_dut'
      )
    )
    self.rx_measurements = cellular_arg_parser.get_measurements_to_test(
      rf.RfDirection.DOWNLINK, args, nr5g_sub6.RxMeasurementType
    )

    self.band_range = rf.get_band_range_name(
      technology=self.technology, band=self.band
    )

    # Determine channel range within the band (low, mid, high)
    if self.is_tx_being_measured:
      rf_direction = rf.RfDirection.UPLINK
      channel = self.ul_channel
    else:
      rf_direction = rf.RfDirection.DOWNLINK
      channel = self.dl_channel
    if self.channel_range is None:
      self.channel_range = rf.get_band_channel_range_name(
        technology=self.technology, band=self.band, channel=channel,
        rf_direction=rf_direction, dl_bandwidth=self.rx_bandwidth,
        ul_bandwidth=self.tx_bandwidth
      )

  @property
  def band_prefix(self):
    """Prefix in the band name such as B for NR5G SUB6 (example n5)."""
    return 'n'

  def get_channel_number(self):
    """Get channel E-ARFCN based on test case configuration.

    Only looks up channel number if channel is defined as L, M or H that
    represents low channel, mid channel and high channel, respectively.

    Returns:
      Downlink E-ARFCN.
    """
    if self.rf_channel_map and not str(self.channel).isdigit():
      tech_chs = (
        self.rf_channel_map['RF_TEST_CHANNELS'][self.technology.name]
      )
      band_chs = tech_chs[self.band_name]
      bw_chs = band_chs[f'{self.tx_bandwidth.name[3:-3]}MHz']
      self.channel = int(bw_chs[self.channel])
    else:
      self.channel = int(self.channel)

  @property
  def expected_tx_power_dbm(self):
    """Expected Tx power in dBm - used for RF test equipment.

    Returns:
      Expected Tx power in dBm.
    """
    if self.txp_with_offset == rf.PowerLevel.MAX:
      return 25
    elif self.txp_with_offset == rf.PowerLevel.MIN:
      return -50
    return round(float(self.txp_with_offset), 3)

  def build_phase_name(self):
    """Build test phase name using CTE common format.

    Examples:
      tx: NR5G_M-n1_LCH385000_RX0_RX1_RX2_RX3_TX_MAIN_BW10_SC15_DFT_S_OFDM_QPSK_50@0_TxPMAX_tx_quality  # pylint: disable=line-too-long
      rx:

    Returns:
      Test phase name.
    """
    bandwidth = self.tx_bandwidth.name.replace('_', '')[:-3]
    modulation = self.tx_modulation.name.replace('MOD_', '')
    waveform_mod = self.tx_waveform.name.replace('_', '-')

    if self.is_tx_being_measured and self.is_rx_being_measured:
      postfix = 'quality'
      direction = 'ul'
      vid = self.tx_route
      measured_power = f'_TXP{self.txp_with_offset:.3f}'
    elif self.is_tx_being_measured:
      postfix = 'tx_quality'
      direction = 'ul'
      vid = self.tx_route
      measured_power = f'_TXP{self.txp_with_offset:.3f}'
    elif self.is_rx_being_measured:
      if self.rx_waveform == 'ARB':
        postfix = 'rx_quality_arb'
      else:
        postfix = 'rx_quality_cw'
      direction = 'dl'
      vid = self.rx_route
      measured_power = f'_RXP{self.rx_power_dbm}'
    else:
      raise ValueError(
        f'No Rx or Tx measurements are enabled for test phase with arguments'
        f' of {self.__dict__}'
      )

    if self.rx_rf_paths:
      rx_rf_paths_name = '_' + self.rx_rf_paths.replace(',', '_')
    else:
      rx_rf_paths_name = ''

    tas_state = '_TX'
    if self.tx_tas_state is not None and self.rx_tas_state is not None:
      tas_state = f'-TXTAS{self.tx_tas_state}-RXTAS{self.rx_tas_state}'

    phase_name = (
      f'{self.technology.name.split("_")[0]}'
      f'_{self.band_range.value[0]}-{self.band_prefix}{self.band}'
      f'_{self.channel_range.value}'
      f'{self.channel_or_frequency_in_phase_meas_name(direction=direction)}'
      f'{rx_rf_paths_name}{tas_state}'
      f'-CID{self.cid}'
      f'-VID{vid}'
      f'_{self.tx_ant}'
      f'_{bandwidth}'
      f'_SC{int(self.tx_subcarrier_spacing.value / 1000)}'
      f'_{waveform_mod}'
      f'_{modulation}'
      f'_{self.tx_rb_num}@{self.tx_rb_pos}'
      f'{measured_power}'
      f'_{self.power_class}'
      f'_{postfix}'
    )

    if direction == 'dl':
      if (
          nr5g_sub6.is_downlink_only_band(self.band) is True
      ):
        phase_name = (
          f'{self.technology.name.split("_")[0]}'
          f'_{self.band_range.value[0]}-{self.band_prefix}{self.band}'
          f'_{self.channel_range.value}'
          f'{self.channel_or_frequency_in_phase_meas_name(direction=direction)}'  # pylint: disable=line-too-long
          f'_CID{self.cid}_VID{vid}'
          f'{rx_rf_paths_name}'
          f'_{postfix}'
        )

    phase_name = self.insert_sku_into_name(phase_name)

    if self.meas_name_prefix is not None:
      phase_name = f'{self.meas_name_prefix}_{phase_name}'
    if self.meas_name_postfix is not None:
      phase_name = f'{phase_name}_{self.meas_name_postfix}'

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
      NR5G_M-n1_LCH385000_TX_MAIN_Ant2_BW10_SC15_DFT_S_OFDM_QPSK_50@0_TxPMAX_tx_power_dbm  # pylint: disable=line-too-long

    Args:
      meas_name:  Measurement short name to build full name for.

    Returns:
      Measurement full name.
    """
    tx_bandwidth = self.tx_bandwidth.name.replace('_', '')[:-3]
    tx_modulation = self.tx_modulation.name.replace('MOD_', '')
    waveform_mod = self.tx_waveform.name.replace('_', '-')

    tas_state = ''
    if self.tx_tas_state is not None and self.rx_tas_state is not None:
      tas_state = f'TAS{self.tx_tas_state}-RXTAS{self.rx_tas_state}'

    name = (
      f'{self.technology.name.split("_")[0]}'
      f'_{self.band_range.value[0]}-{self.band_prefix}{self.band}'
      f'_{self.channel_range.value}'
      f'{self.channel_or_frequency_in_phase_meas_name(direction="ul")}'
      f'_TX{tas_state}'
      f'-CID{self.cid}'
      f'-VID{self.tx_route}'
      f'_{self.tx_ant}'
      f'_{tx_bandwidth}'
      f'_SC{int(self.tx_subcarrier_spacing.value / 1000)}'
      f'_{waveform_mod}'
      f'_{tx_modulation}'
      f'_{self.tx_rb_num}RB@{self.tx_rb_pos}'
      f'_TXP{self.txp_with_offset:.3f}'
      f'_{self.power_class}'
      f'_{meas_name}'
    )

    name = self.insert_sku_into_name(name)

    if self.meas_name_prefix is not None:
      name = f'{self.meas_name_prefix}_{name}'
    if self.meas_name_postfix is not None:
      name = f'{name}_{self.meas_name_postfix}'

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
          meas_name=meas_name,
          rx_rf_path=rx_rf_path,
          rx_antenna=rx_antenna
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
      NR5G_SUB6_L-n5_LCH174800_RX0_TX_MAIN_Ant0_BW10_SC15_DFT_S_OFDM_QPSK_50RB@0_TXPMAX_RXP-80.0_rx_power_dbm  # pylint: disable=line-too-long
      NR5G_SUB6_L-n5_LCH174800_RX0_TX_MAIN_Ant0_BW10_SC15_DFT_S_OFDM_QPSK_50RB@0_TXPMAX_RXP-80.0_rx_estimated_sensitivity_level_dbm  # pylint: disable=line-too-long

    Args:
      meas_name:  Measurement short name to build full name for.
      rx_rf_path:  Rx RF path name.
      rx_antenna:  Rx antenna.

    Returns:
      Measurement full name.
    """
    rx_bandwidth = self.rx_bandwidth.name.replace('_', '')[:-3]

    rx_power = (
      self.rx_sen_dbm if ('sensitivity' in meas_name or 'snr' in meas_name)
      else self.rx_power_dbm
    )

    if (

        nr5g_sub6.is_downlink_only_band(self.band) is False
    ):
      tx_modulation = self.tx_modulation.name.replace('MOD_', '')
      waveform_mod = self.tx_waveform.name.replace('_', '-')

      full_meas_name = (
        f'{self.technology.name.split("_")[0]}'
        f'_{self.band_range.value[0]}-{self.band_prefix}{self.band}'
        f'_{self.channel_range.value}'
        f'{self.channel_or_frequency_in_phase_meas_name(direction="dl")}'
        f'_{rx_rf_path}'
        f'-CID{self.cid}'
        f'-VID{self.rx_route}'
        f'_{rx_antenna}'
        f'_{rx_bandwidth}'
        f'_SC{int(self.tx_subcarrier_spacing.value / 1000)}'
        f'_{waveform_mod}'
        f'_{tx_modulation}'
        f'_{self.tx_rb_num}RB@{self.tx_rb_pos}'
        f'_RXP{rx_power}'
        f'_{meas_name}'
      )

    else:
      # No Tx present, so do not include any Tx argument values
      full_meas_name = (
        f'{self.technology.name.split("_")[0]}'
        f'_{self.band_range.value[0]}-{self.band_prefix}{self.band}'
        f'_{self.channel_range.value}'
        f'{self.channel_or_frequency_in_phase_meas_name(direction="dl")}'
        f'_{rx_rf_path}'
        f'-CID{self.cid}'
        f'-VID{self.rx_route}'
        f'_{rx_antenna}'
        f'_RXP{rx_power}'
        f'_{meas_name}'
      )

    full_meas_name = self.insert_sku_into_name(full_meas_name)

    if self.meas_name_prefix is not None:
      full_meas_name = f'{self.meas_name_prefix}_{full_meas_name}'
    if self.meas_name_postfix is not None:
      full_meas_name = f'{full_meas_name}_{self.meas_name_postfix}'

    return full_meas_name

  @property
  def ssb_scs(self):
    if self.band in [41, 48, 77, 78, 79]:
      return 'SSB_SCS30'
    else:
      return 'SSB_SCS15'

  @property
  def dl_waveform_info(self):
    """Get the DL waveform info required for this set of arguments.

    Downlink waveform info such as ARB waveform file path and any frequency
    offset is retrieved from RF equipment config yaml file.

    Examples:
      NR5G_SUB6:
        waveform:
            using: lassen
            lassen:
                dir_path: C:/CMW100_WV
                Default:
                    file: SMU_NodeB_NR_Ant0_LTE_NR_10MHz_SCS15_FDD_Sens_MCS_4.wv
                BW5_SCS15_QPSK_FDD:
                    file: SMU_NodeB_NR_Ant0_LTE_NR_5MHz_SCS15_FDD_Sens_MCS_4.wv
                BW10_SCS15_QPSK_FDD:
                    file: SMU_NodeB_NR_Ant0_LTE_NR_10MHz_SCS15_FDD_Sens_MCS_4.wv
                BW20_SCS15_QPSK_FDD:
                    file: SMU_NodeB_NR_Ant0_LTE_NR_20MHz_SCS15_FDD_Sens_MCS_4.wv
                BW40_SCS15_QPSK_FDD:
                    file: SMU_NodeB_NR_Ant0_LTE_NR_40MHz_SCS15_FDD_Sens_MCS_4.wv
              CW:
                  file: None
                  frequency_offset_hz: 3000000
          qualcomm:
              ...

    Returns:
      Dictionary of the waveform file path and any frequency offset to apply.
      Example:
        {
            'file_path': 'C:/CMW100_WV/SMU_NodeB_Ant0_FRC_10MHz_LMT.wv',
            'freq_offset_hz': 0
        }
    """
    if self.test_data is None:
      raise ValueError(
        'NR5G SUB6 dl_waveform_info error:  test_data must be set.'
      )

    wf_config_all = rf_builder.rf_equip_config_dict[
      self.technology.name]['waveform']
    wf_using = wf_config_all['using']
    wf_config_chipset = wf_config_all.get(wf_using, None)
    if wf_config_chipset is None:
      raise ValueError(
        f'Cannot find NR5G SUB6 waveform using of \'{wf_using}\' in the RF'
        f' equipment config file.'
      )
    wf_dir_path = wf_config_chipset['dir_path']
    if self.rx_waveform == 'CW':
      wf_key = self.rx_waveform
    else:
      rx_bandwidth = self.rx_bandwidth.name.replace('_', '')[:-3]
      scs = f'SCS{int(self.tx_subcarrier_spacing.value / 1E3)}'
      modulation = self.tx_modulation.name.replace('MOD_', '')
      duplex = 'FDD'
      wf_key = f'{rx_bandwidth}_{scs}_{modulation}_{duplex}'
      if nr5g_sub6.is_tdd_band(self.band):
        duplex = 'TDD'
        wf_key = f'{rx_bandwidth}_{scs}_{modulation}_{duplex}_{self.ssb_scs}'
    wf_info = wf_config_chipset.get(wf_key, None)
    if wf_info is None:
      raise ValueError('can NOT find waveform file')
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
    # TODO (stukru):  Trigger names are CMW100 specific, need to get from yaml
    if self.rx_sync == rf.RxSync.NO.value:
      if nr5g_sub6.is_tdd_band(self.band):
        trigger_source = 'IF Power'
      else:
        trigger_source = 'IF Power'
        # trigger_source = 'Free Run (No Sync)'
    else:
      if nr5g_sub6.is_tdd_band(self.band):
        if self.rx_waveform == 'ARB':
          trigger_source = 'GPRF GEN1: Restart Marker'
        else:
          trigger_source = 'IF Power'
      else:
        trigger_source = 'IF Power'
        # trigger_source = 'Free Run (Fast Sync)'
    return trigger_source


nr5g_meas_short_name_translator = {
  'tx_power_dbm': 'tx_power',
  'tx_evm_pct': 'evm',
  'tx_evm_low_window_pct': 'evm_low_window',
  'tx_evm_high_window_pct': 'evm_high_window',
  'tx_inband_emissions_pass_fail': 'inband_ems',
  'tx_occupied_bandwidth_mhz': 'obw',
  'tx_sem_pass_fail': 'sem',
  'tx_frequency_error_mhz': 'tx_freq_err',
  'tx_aclr_utra2_pos_dbc': 'aclr_utra2_pos',
  'tx_aclr_utra1_pos_dbc': 'aclr_utra1_pos',
  'tx_aclr_nr_pos_dbc': 'aclr_nr_pos',
  'tx_aclr_utra1_neg_dbc': 'aclr_utra1_neg',
  'tx_aclr_utra2_neg_dbc': 'aclr_utra2_neg',
  'tx_aclr_nr_neg_dbc': 'aclr_nr_neg',
  'tx_spectrum_flatness_rp1_db': 'spectrum_flatness_rp1',
  'tx_spectrum_flatness_rp2_db': 'spectrum_flatness_rp2',
  'tx_spectrum_flatness_maxr1_minr2_db': 'spectrum_flatness_maxr1_minr2',
  'tx_spectrum_flatness_maxr2_minr1_db': 'spectrum_flatness_maxr2_minr1',
  'tx_iq_origin_offset_db': 'iq_origin_offset',
  'tx_gain_imbalance_db': 'gain_imbalance',
  'tx_quadrature_error_deg': 'quadrature_error',
  'rx_power_dbm': 'rx_power',
  'rx_rsrp_dbm': 'rx_rsrp',
  'rx_estimated_sensitivity_level_dbm': 'rx_estimated_sensitivity',
  'rx_sensitivity_level_dbm': 'rx_sensitivity_level',
  'rx_frequency_error_mhz': 'rx_freq_err',
  'rx_bler_pct': 'rx_bler',
  'rx_fer_pct': 'rx_fer',
}
