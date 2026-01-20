"""Test phase method argument parser for NR5G mmWave tests."""
from typing import Dict
import os
from cte_test.common.lib.toolkit.rf import defines as rf
from cte_test.common.lib.toolkit.rf.nr5g_mmw import defines as nr5g_mmw
from station_build_lib import rf_builder
from station_build_lib.parser import cellular_arg_parser

current_scu_path = None


class Nr5gMmWaveVerifyArgs(cellular_arg_parser.CellularVerifyArgs):
  """NR5G SUB6 verify test arguments."""

  def __init__(self, args: Dict[str, str], **kwargs):
    super().__init__(args, **kwargs)
    self.technology = rf.Technology.NR5G_MMW
    self.band = int(args['band'])
    self.rx_bandwidth = nr5g_mmw.Bandwidth[f"BW_{args['rx_bandwidth']}MHZ"]
    self.tx_bandwidth = nr5g_mmw.Bandwidth[f"BW_{args['tx_bandwidth']}MHZ"]
    self.tx_modulation = nr5g_mmw.Modulation[f"MOD_{args['tx_modulation']}"]
    self.tx_waveform = nr5g_mmw.Waveform[args['tx_waveform']]
    self.tx_subcarrier_spacing = nr5g_mmw.SubcarrierSpacing[
      f"SC_{args['tx_subcarrier_spacing']}KHZ"
    ]
    self.tx_rb_pos = int(args['tx_rb_pos'])
    self.tx_rb_num = int(args['tx_rb_num'])
    self.pwr_step = float(args.get('pwr_step', 0.0))
    self.head_idx = int(args.get('head_idx', 0))
    self.bank_idx = int(args.get('bank_idx', 0))
    self.beam_idx = args.get('beam_idx', None)
    self.rx_awv_list = args.get('rx_awv_list', None)
    self.polar = args.get('polar', 'V-POL')
    self.rx_meas_count = int(args.get('rx_meas_count', '1'))
    self.rx_ber_blocks = int(args.get('rx_ber_blocks', '100'))
    self.meas_delay_ms = int(args.get('meas_delay_ms', '0'))
    self.get_channel_number()
    _, self.dl_channel, self.ul_channel = nr5g_mmw.get_earfcn_info(
      self.band, self.channel)
    _, self.dl_frequency, self.ul_frequency = nr5g_mmw.earfcn_to_freq(
      self.band, self.channel)

    self.tx_measurements = cellular_arg_parser.get_measurements_to_test(
      rf.RfDirection.UPLINK, args, nr5g_mmw.TxMeasurementType
    )
    self.rx_measurements = cellular_arg_parser.get_measurements_to_test(
      rf.RfDirection.DOWNLINK, args, nr5g_mmw.RxMeasurementType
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
    if self.tx_power_dbm == rf.PowerLevel.MAX:
      return 25
    elif self.tx_power_dbm == rf.PowerLevel.MIN:
      return -50
    return round(float(self.tx_power_dbm), 3)

  def build_phase_name(self):
    """Build test phase name using CTE common format.

    Examples:
      tx: NR5G_mmW-n257_LF26550.0_H0B0_V0_V-POL_TX_BW100_SC120_CP_OFDM_64QAM_66@0_TXP25.000_BACKOFF_V0_H0_tx_quality  # pylint: disable=line-too-long
      rx: NR5G_mmW-n257_LF26550.0_H0B0_V0H0_V-POL_BW100_SC120_CP_OFDM_64QAM_rx_quality # pylint: disable=line-too-long

    Returns:
      Test phase name.
    """
    bandwidth = self.tx_bandwidth.name.replace('_', '')[:-3]
    modulation = self.tx_modulation.name.replace('MOD_', '')

    if self.is_tx_being_measured and self.is_rx_being_measured:
      postfix = 'quality'
      direction = 'ul'
    elif self.is_tx_being_measured:
      postfix = 'tx_quality'
      direction = 'ul'
    elif self.is_rx_being_measured:
      postfix = 'rx_quality'
      direction = 'dl'
    else:
      raise ValueError(
        f'No Rx or Tx measurements are enabled for test phase with arguments'
        f' of {self.__dict__}'
      )

    if direction == 'dl':
      phase_name = (
        f'NR5G_{self.band_range.value[0]}-{self.band_prefix}{self.band}'  # pylint: disable=f-string-without-interpolation disable=line-too-long
        f'_{self.channel_range.value}'
        f'{self.channel_or_frequency_in_phase_meas_name(direction=direction)}'
        f'_Beam{self.beam_idx}'
        f'_{self.polar}'
        f'_{bandwidth}'
        f'_SC{int(self.tx_subcarrier_spacing.value / 1000)}'
        f'_{self.tx_waveform.name}'
        f'_{modulation}'
        f'_{postfix}'
      )
    else:
      if self.pwr_step == 0:
        txp = 'TXPMAX'
      else:
        if int(self.tx_power_dbm) < 0:
          txp = 'TXPMIN'
        else:
          txp = f'TXP{(float(self.tx_power_dbm) - float(self.pwr_step)):.1f}'
      phase_name = (
        f'NR5G_{self.band_range.value[0]}-{self.band_prefix}{self.band}'  # pylint: disable=f-string-without-interpolation disable=line-too-long
        f'_{self.channel_range.value}'
        f'{self.channel_or_frequency_in_phase_meas_name(direction=direction)}'
        f'_Beam{self.beam_idx}'
        f'_{self.polar}_TX'
        f'_BW{bandwidth}'
        f'_SC{int(self.tx_subcarrier_spacing.value / 1000)}'
        f'_{self.tx_waveform.name}'
        f'_{modulation}'
        f'_{self.tx_rb_num}@{self.tx_rb_pos}'
        f'_{txp}'
        f'_{postfix}'
      )

    phase_name = self.insert_sku_into_name(phase_name)

    if self.meas_name_prefix is not None:
      phase_name = f'{self.meas_name_prefix}_{phase_name}'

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
      NR5G_mmW-n257_LF26550.0_H0B0_V0_V-POL_TX_BW100_SC120_CP_OFDM_64QAM_66RB@0_TXP25.000_BACKOFF_V0_H0_tx_power_dbm  # pylint: disable=line-too-long

    Args:
      meas_name:  Measurement short name to build full name for.

    Returns:
      Measurement full name.
    """
    tx_bandwidth = self.tx_bandwidth.name.replace('_', '')[:-3]
    tx_modulation = self.tx_modulation.name.replace('MOD_', '')
    if self.pwr_step == 0:
      txp = 'TXPMAX'
    else:
      if int(self.tx_power_dbm) < 0:
        txp = 'TXPMIN'
      else:
        txp = f'TXP{(float(self.tx_power_dbm) - float(self.pwr_step)):.1f}'

    name = (
      f'NR5G_{self.band_range.value[0]}-{self.band_prefix}{self.band}'  # pylint: disable=f-string-without-interpolation disable=line-too-long
      f'_{self.channel_range.value}'
      f'{self.channel_or_frequency_in_phase_meas_name(direction="ul")}'
      f'_Beam{self.beam_idx}'
      f'_{self.polar}_TX'
      f'_{tx_bandwidth}'
      f'_SC{int(self.tx_subcarrier_spacing.value / 1000)}'
      f'_{self.tx_waveform.name}'
      f'_{tx_modulation}'
      f'_{self.tx_rb_num}RB@{self.tx_rb_pos}'
      f'_{txp}'
      f'_{meas_name}'
    )

    name = self.insert_sku_into_name(name)

    if self.meas_name_prefix is not None:
      name = f'{self.meas_name_prefix}_{name}'

    return name

  def build_rx_measurement_full_names(self):
    """Build Rx measurement full name.

    Returns:
      List of measurements full name and short name.
    """
    meas_info_list = []
    for polar in self.polar.split(','):
      for meas_name in self.rx_measurement_names:
        full_meas_name = self.build_rx_measurement_full_name(
          meas_name=meas_name,
          polar=polar
        )
        meas_info = {
          'key_name': f'{polar}_{meas_name}',
          'full_name': full_meas_name,
        }
        meas_info_list.append(meas_info)
    return meas_info_list

  def build_rx_measurement_full_name(
      self, meas_name, polar
  ):
    """Build Rx measurement full name using CTE common format.

    Examples:
      NR5G_mmW-n257_LF26550.0_H0B0_V0H0_V-POL_BW100_SC120_CP_OFDM_64QAM_RXP-75.5_rx_power_dbm  # pylint: disable=line-too-long
      NR5G_mmW-n257_LF26550.0_H0B0_V0H0_V-POL_BW100_SC120_CP_OFDM_64QAM_RXP-75.5_rx_ber_pct  # pylint: disable=line-too-long

    Args:
      meas_name:  Measurement short name to build full name for.
      polar:  Rx RF path name.

    Returns:
      Measurement full name.
    """
    rx_bandwidth = self.rx_bandwidth.name.replace('_', '')[:-3]

    rx_power = (
      self.rx_sen_dbm if ('sensitivity' in meas_name or 'snr' in meas_name)
      else self.rx_power_dbm
    )

    tx_modulation = self.tx_modulation.name.replace('MOD_', '')

    full_meas_name = (
      f'NR5G_{self.band_range.value[0]}-{self.band_prefix}{self.band}'  # pylint: disable=f-string-without-interpolation disable=line-too-long
      f'_{self.channel_range.value}'
      f'{self.channel_or_frequency_in_phase_meas_name(direction="dl")}'
      f'_Beam{self.beam_idx}'
      f'_{polar}'
      f'_{rx_bandwidth}'
      f'_SC{int(self.tx_subcarrier_spacing.value / 1000)}'
      f'_{self.tx_waveform.name}'
      f'_{tx_modulation}'
      f'_RXP{rx_power}'
      f'_{meas_name}'
    )

    full_meas_name = self.insert_sku_into_name(full_meas_name)

    if self.meas_name_prefix is not None:
      full_meas_name = f'{self.meas_name_prefix}_{full_meas_name}'

    return full_meas_name

  @property
  def dl_waveform_info(self):
    """Get the DL waveform info required for this set of arguments.

    Downlink waveform info such as ARB waveform file path and any frequency
    offset is retrieved from RF equipment config yaml file.

    Examples:
      NR5G_MMW:
        waveform:
            using: alcedo
            alcedo:
                dir_path: C:/WaveForm_MTK
                Default:
                    file: NR_FR2_NSFT_cs3_BW100M_SCS120_QPSK_W2109.wv
                BW100_SCS120_QPSK:
                    file: NR_FR2_NSFT_cs3_BW100M_SCS120_QPSK_W2109.wv
                BW100_SCS120_16QAM:
                    file: NR_FR2_NSFT_cs3_BW100M_SCS120_16QAM_W2109.wv
                BW100_SCS120_64QAM:
                    file: NR_FR2_NSFT_cs3_BW100M_SCS120_64QAM_W2109.wv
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
        'NR5G MMW dl_waveform_info error:  test_data must be set.'
      )

    wf_config_all = rf_builder.rf_equip_config_dict[
      self.technology.name]['waveform']
    wf_using = wf_config_all['using']
    wf_config_chipset = wf_config_all.get(wf_using, None)
    if wf_config_chipset is None:
      raise ValueError(
        f'Cannot find NR5G MMW waveform using of \'{wf_using}\' in the RF'
        f' equipment config file.'
      )
    wf_dir_path = wf_config_chipset['dir_path']
    if self.rx_waveform == 'CW':
      wf_key = self.rx_waveform
    else:
      rx_bandwidth = self.rx_bandwidth.name.replace('_', '')[:-3]
      scs = f'SCS{int(self.tx_subcarrier_spacing.value / 1E3)}'
      modulation = self.tx_modulation.name.replace('MOD_', '')
      wf_key = f'{rx_bandwidth}_{scs}_{modulation}'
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
    if self.rx_sync == rf.RxSync.NO.value:
      trigger_source = 'IF Power'
    else:
      trigger_source = 'Free Run (Fast Sync)'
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
