"""rf builder"""
from typing import Dict, List, Union
from utilities import rf_path_map
from utilities import common
# from utilities.gnss_arg_parser import GnssVerifyArgs
# from utilities.lte_arg_parser import LteVerifyArgs
# from utilities.wifi_arg_parser import WifiVerifyArgs
# from utilities.nr5g_sub6_arg_parser import Nr5gSub6VerifyArgs
# from utilities.uwb_arg_parser import UwbVerifyArgs
from cte_test.common.lib.toolkit.rf import defines as rf_def
from cte_test.common.lib.toolkit.rf.nr5g_sub6 import defines as nr5g_sub6
# from cte_test.rf.test_phases import cellular
import station_build_lib
from station_build_lib.parser.gnss_arg_parser import GnssVerifyArgs
from station_build_lib.parser.lte_arg_parser import LteVerifyArgs
from station_build_lib.parser.nr5g_sub6_arg_parser import Nr5gSub6VerifyArgs
from station_build_lib import rf_builder
from station_build_lib.parser.nb_iot_arg_parser import NbIoTVerifyArgs


def meas_info_gen(
    phase_name: str,
    method_name: str,
    method_args: Dict[str, str],
    phase_gen_params: Dict[str, str],
) -> List[Dict[str, str]]:
  """Generates the measurement info list for given phase for example.

  Example:
    [
     {'full_name: 'phase1_meas1', 'key_name': 'meas1'},
     {'full_name: 'phase1_meas2', 'key_name': 'meas2'}
    ]

  Args:
    phase_name: The phase name.
    method_name: method name of the phase.
    method_args: method arguments in the phase.
    phase_gen_params: parameter that used to generate a phase.
  Returns:
    All of the measurement info in given phase.
  """
  technology = phase_gen_params.get("technology", None)

  # append 'phase_generation_params' into 'method_params'
  if isinstance(phase_gen_params, dict):
    method_args.update(phase_gen_params)
  del phase_gen_params
  meas_info_list = []
  if method_name.endswith("instrument_init"):
    technology_enum = rf_def.Technology[technology]
    meas_info_list = rf_path_map.RfPathHelper.build_loss_measurements_by_tech(
      test_data=None, technology=technology_enum, meas_info_format=True
    )
    return meas_info_list
  if method_name.endswith(("dut_init", "dut_teardown", "instrument_teardown")):
    meas_names = ["status"]
    for meas_name in meas_names:
      meas_info = {
        "full_name": f"{phase_name}_{meas_name}",
        "key_name": meas_name,
      }
      meas_info_list.append(meas_info)
      return meas_info_list
  if technology == rf_def.Technology.LTE.name:
    args = LteVerifyArgs(
      # args=method_args, rf_channel_map=cellular.station_info.rf_channels_map
      args=method_args, rf_channel_map=rf_builder.RF_CHANNELS_MAP
    )
  elif technology == rf_def.Technology.NR5G_SUB6.name:
    args = Nr5gSub6VerifyArgs(
      # args=method_args, rf_channel_map=cellular.station_info.rf_channels_map
      args=method_args, rf_channel_map=rf_builder.RF_CHANNELS_MAP
    )
  # elif technology == rf_def.Technology.NB_IOT.name:
  elif technology == "NBIOT":
    args = NbIoTVerifyArgs(
      args=method_args, rf_channel_map=rf_builder.RF_CHANNELS_MAP
    )
  elif technology == rf_def.Technology.GNSS.name:
    args = GnssVerifyArgs(
      # args=method_args, rf_channel_map=cellular.station_info.rf_channels_map
      args=method_args, rf_channel_map=rf_builder.RF_CHANNELS_MAP
    )
  # elif technology == rf_def.Technology.WIFI.name:
  #     args = WifiVerifyArgs(args=method_args)
  # elif technology == rf_def.Technology.UWB.name:
  #     args = UwbVerifyArgs(args=method_args)
  else:
    raise ValueError(f'Technology "{technology}" is not supported.')

  if args.tx_measurements:
    tx_meas_info_list = build_tx_measurement_full_names(args)
    meas_info_list.extend(tx_meas_info_list)

  if args.rx_measurements:
    rx_meas_info_list = build_rx_measurement_full_names(args)
    meas_info_list.extend(rx_meas_info_list)

  return meas_info_list


def build_tx_measurement_full_names(
    args: Union[
      LteVerifyArgs, Nr5gSub6VerifyArgs, GnssVerifyArgs
    ],
):
  """build tx measurement full name

  Returns:
    List of measurements full name and key_name
  """
  meas_info_list = []
  for meas_name in args.tx_measurement_names:  # meas_name=tx_power_dbm
    meas_info_list.extend(
      build_tx_measurement_full_name_cte(args, meas_name)
    )

    # if cellular.station_info.phase_meas_name_format == "CTE":
    #     if args.technology == rf_def.Technology.UWB:
    #         meas_info_list.extend(
    #             args.build_tx_measurement_full_name_cte(meas_name)
    #         )
    #     else:
    #         meas_info_list.extend(
    #             build_tx_measurement_full_name_cte(args, meas_name)
    #         )
    # elif cellular.station_info.phase_meas_name_format == "GTR":
    #     full_meas_name = args.build_tx_measurement_full_name_gtr(meas_name)
    #     meas_info = {"key_name": meas_name, "full_name": full_meas_name}
    #     meas_info_list.append(meas_info)
    # else:
    #     raise ValueError(
    #         f"LTE build_phase_name error: PHASE_MEASUREMENT_NAME_TYPE
    #         value of "
    #         f"{cellular.station_info.phase_meas_name_format} is not
    #         supported"
    #     )
  return meas_info_list


def build_tx_measurement_full_name_cte(args, meas_name):
  meas_info_list = []
  tx_band_width = int(args.tx_bandwidth.value / 1e6)
  # if args.technology == rf_def.Technology.WIFI:
  #     tx_antenna = rf_path_map.RfPathHelper.query_antenna(
  #         technology=args.technology,
  #         band=args.band_name,
  #         tx_rf_path=args.tx_rf_paths,
  #         station_rf_path_scheme=args.station_rf_path_scheme,
  #     )
  # else:
  #     tx_antenna = rf_path_map.RfPathHelper.get_antenna(
  #         technology=args.technology,
  #         band=args.band_name,
  #         rf_path=args.tx_rf_paths,
  #         station_rf_path_scheme=args.station_rf_path_scheme,
  #     )

  config_data = station_build_lib.config_yaml_dict
  # Theta (Vertical) polarization
  turn_angle_setting = config_data["rz1800"]["switch"]["turn_angle_setting"]
  theta_angle_list, theta_is_contain_start = common.build_angle_list(
    turn_angle_setting
  )
  # Phi (horizontal) polarization
  turn_angle_setting = config_data["rz1800"]["turn_table"]["turn_angle_setting"]
  phi_angle_list, phi_is_contain_start = common.build_angle_list(
    turn_angle_setting)
  if args.technology == rf_def.Technology.WIFI:
    channel = f"{args.channel}-{args.center_freq}"
    if args.channel > 5950:
      channel = args.center_freq
    prefix_full_meas_name = (
      f"{args.technology.name}"
      f"_{args.standard.name}"
      f"_{args.band_name}"
      f"_CH{channel}"
      f"_{args.tx_ant}"
      f"_BW{tx_band_width}"
      f"_{args.data_rate.name}"
      f"_TxP{args.tx_power_dbm}"
    )

  elif args.technology == rf_def.Technology.NB_IOT:
    prefix_full_meas_name = (
      f"{args.technology.name}"
      f"_{args.band_name}"
      f"_CH{args.channel}"
      f"_{args.tx_ant}"
      f"_BW{tx_band_width}"
      f"_TxP{args.tx_power_dbm}"
    )

  else:
    tx_modulation = args.tx_modulation.name.replace("MOD_", "")

    if args.tx_waveform == nr5g_sub6.Waveform.DFT_S_OFDM:
      tx_waveform = "DFT-s-OFDM"
    else:
      tx_waveform = "CP-OFDM"

    tx_subcarrier_spacing = ""
    technology = args.technology.name
    if args.technology == rf_def.Technology.NR5G_SUB6:
      technology = "NR5G"
      tx_subcarrier_spacing = \
        f"_SC{int(args.tx_subcarrier_spacing.value / 1000)}"

    # tx_rf_path = args.rf_path_name_translator(args.tx_rf_paths)
    prefix_full_meas_name = (
      f"{technology}"
      f"_{args.band_range.value[0]}-{args.band_prefix}{args.band}"
      f"_{args.channel_range.value}F{args.ul_frequency_mhz}"
      f"_{args.tx_ant}"
      f"_BW{tx_band_width}{tx_subcarrier_spacing}"
      f"_{tx_waveform}"
      f"_{tx_modulation}"
      f"_{args.tx_rb_num}RB@{args.tx_rb_pos}"
      f"_TxP{args.tx_power_dbm}"
    )

  for phi_angle in phi_angle_list:
    if phi_is_contain_start is False and phi_angle == 0:
      continue
    for theta_angle in theta_angle_list:
      if theta_is_contain_start is False and theta_angle == 0:
        continue
      for polar in [0, 1]:
        full_meas_name, key_name = common.build_meas_info_full_key_name(
          polar=polar,
          prefix_full_meas_name=prefix_full_meas_name,
          phi_angle=phi_angle,
          theta_angle=theta_angle,
          meas_name=meas_name,
        )
        meas_info = {"key_name": key_name, "full_name": full_meas_name}
        meas_info_list.append(meas_info)
  full_meas_name = {"key_name": "TRP",
                    "full_name": f"{prefix_full_meas_name}_TRP"}
  meas_info_list.append(full_meas_name)
  return meas_info_list


def build_rx_measurement_full_names(
    args: Union[LteVerifyArgs, Nr5gSub6VerifyArgs, GnssVerifyArgs],
):
  """Build Rx measurement full name.
  Args:
    args:LteVerifyArgs or Nr5gSub6VerifyArgs

  Returns:
    List of measurements full name and short name.
  """
  meas_info_list = []
  # for rx_rf_path in args.rx_rf_paths.split(","):
  # if args.technology == rf_def.Technology.WIFI:
  #     rx_antenna = rf_path_map.RfPathHelper.query_antenna(
  #         technology=args.technology,
  #         band=args.band_name,
  #         rx_rf_path=rx_rf_path,
  #         station_rf_path_scheme=args.station_rf_path_scheme,
  #     )
  # else:
  #     rx_antenna = rf_path_map.RfPathHelper.get_antenna(
  #         technology=args.technology,
  #         band=args.band_name,
  #         rf_path=rx_rf_path,
  #         station_rf_path_scheme=args.station_rf_path_scheme,
  #     )
  if args.rx_rf_paths.upper() == "PRX":
    rx_antenna = args.prx_ant
  elif args.rx_rf_paths.upper() == "DRX":
    rx_antenna = args.drx_ant
  else:
    raise ValueError("rx_rf_paths must be 'PRX' or 'DRX'")

  for meas_name in args.rx_measurement_names:
    meas_info_list.extend(
      build_rx_measurement_full_name_cte(
        args=args,
        meas_name=meas_name,
        rx_antenna=rx_antenna
      )
    )

    # if cellular.station_info.phase_meas_name_format == "CTE":
    #     meas_info_list.extend(
    #         build_rx_measurement_full_name_cte(
    #             args=args,
    #             meas_name=meas_name,
    #             rx_antenna=rx_antenna,
    #         )
    #     )
    # elif cellular.station_info.phase_meas_name_format == "GTR":
    #     full_meas_name = args.build_rx_measurement_full_name_gtr(
    #         meas_name=meas_name, rx_rf_path=rx_rf_path, rx_antenna=rx_antenna
    #     )
    #     meas_info = {"key_name": meas_name, "full_name": full_meas_name}
    #     meas_info_list.append(meas_info)
    # else:
    #     raise ValueError(
    #         f"LTE build_phase_name error:  PHASE_MEASUREMENT_NAME_TYPE value
    #         of"
    #         f" {cellular.station_info.phase_meas_name_format} is not
    #         supported."
    #     )
  return meas_info_list


def build_rx_measurement_full_name_cte(args, meas_name, rx_antenna):
  """Build Rx measurement full name using CTE common format.

  Examples:
    LTE_M-B1_LCH50_RX0_TX_MAIN_Ant2_BW10_QPSK_50RB@0_TxPMAXRxP-80.0_rx_estimated_sensitivity_dbm  # pylint: disable=line-too-long

  Args:
    args: LteVerifyArgs or Nr5gSub6VerifyArgs
    meas_name:  Measurement short name to build full name for.
    rx_rf_path:  Rx RF path name.
    rx_antenna:  Rx antenna.

  Returns:
    Measurement full name.
  """
  meas_info_list = []
  if args.technology == rf_def.Technology.GNSS:
    prefix_full_meas_name = (
      f"{args.technology.name}"
      f"_{args.band}"
      f"_{args.measured_frequency}"
      f"_{args.rx_rf_paths}"
      f"_{rx_antenna}"
      f"_RxP{args.rx_power_level}"
    )
  elif args.technology == rf_def.Technology.WIFI:
    tx_band_width = int(args.tx_bandwidth.value / 1e6)
    prefix_full_meas_name = (
      f"{args.technology.name}"
      f"_{args.band_name}-{args.channel}"
      f"_F{args.center_freq}"
      f"_Chain{args.rx_rf_paths}_{rx_antenna}"
      f"_BW{tx_band_width}"
      f"_RxP{args.power_level}"
    )
  elif args.technology == rf_def.Technology.NB_IOT:
    prefix_full_meas_name = (
      f"{args.technology.name}"
      f"_{args.band_range.value[0]}-{args.band_prefix}{args.band}"
      f"_{args.channel_range.value}F{args.dl_frequency_mhz}"
      f"_{args.rx_rf_paths}"
      f"_{rx_antenna}"
      f"_BW{args.rx_bandwidth}"
      f"_RxP{args.rx_power_dbm}"
    )
  else:
    rx_rf_path = args.rf_path_name_translator(args.rx_rf_paths)
    rx_bandwidth = int(args.rx_bandwidth.value / 1e6)
    technology = args.technology.name
    if args.technology == rf_def.Technology.NR5G_SUB6:
      technology = "NR5G"
    if args.tx_waveform == nr5g_sub6.Waveform.DFT_S_OFDM:
      tx_waveform = "DFT-s-OFDM"
    else:
      tx_waveform = "CP-OFDM"
    tx_modulation = args.tx_modulation.name.replace("MOD_", "")
    # if args.tx_rf_paths:
    #     tx_rf_path = args.rf_path_name_translator(args.tx_rf_paths)
    #     prefix_full_meas_name = (
    #         f"{technology}"
    #         f"_{args.band_range.value[0]}-{args.band_prefix}{args.band}"
    #         f"_{args.channel_range.value}F{args.dl_frequency_mhz}"
    #         f"_{tx_rf_path}{rx_rf_path}"
    #         f"_{rx_antenna}"
    #         f"_BW{rx_bandwidth}"
    #         f"_SC{int(args.tx_subcarrier_spacing.value / 1000)}"
    #         f"_{tx_waveform}"
    #         f"_{tx_modulation}"
    #         f"_{args.tx_rb_num}RB@{args.tx_rb_pos}"
    #         f"_RxP{args.rx_power_dbm}"
    #     )
    # else:
    # No Tx present, so do not include any Tx argument values
    prefix_full_meas_name = (
      f"{technology}"
      f"_{args.band_range.value[0]}-{args.band_prefix}{args.band}"
      f"_{args.channel_range.value}F{args.dl_frequency_mhz}"
      f"_{rx_rf_path}"
      f"_{rx_antenna}"
      f"_BW{rx_bandwidth}"
      f"_SC{args.tx_subcarrier_spacing}"
      f"_{tx_waveform}"
      f"_{tx_modulation}"
      f"_{args.tx_rb_num}RB@{args.tx_rb_pos}"
      f"_RxP{args.rx_power_dbm}"
    )
  config_data = station_build_lib.config_yaml_dict
  # Theta (Vertical) polarization
  turn_angle_setting = config_data["rz1800"]["switch"]["turn_angle_setting"]
  theta_angle_list, theta_is_contain_start = common.build_angle_list(
    turn_angle_setting
  )
  # Phi (horizontal) polarization
  turn_angle_setting = config_data["rz1800"]["turn_table"]["turn_angle_setting"]
  phi_angle_list, phi_is_contain_start = common.build_angle_list(
    turn_angle_setting)
  for phi_angle in phi_angle_list:
    if phi_is_contain_start is False and phi_angle == 0:
      continue
    for theta_angle in theta_angle_list:
      if theta_is_contain_start is False and theta_angle == 0:
        continue
      for polar in [0, 1]:
        full_meas_name, key_name = common.build_meas_info_full_key_name(
          polar=polar,
          prefix_full_meas_name=prefix_full_meas_name,
          phi_angle=phi_angle,
          theta_angle=theta_angle,
          meas_name=meas_name,
        )
        meas_info = {"key_name": key_name, "full_name": full_meas_name}
        meas_info_list.append(meas_info)
  if args.technology == rf_def.Technology.GNSS.name:
    full_meas_name = {"key_name": "TRP", "full_name":
      f"{prefix_full_meas_name}_CNo_Total"}
  else:
    full_meas_name = {"key_name": "TRP", "full_name":
      f"{prefix_full_meas_name}_RX_Total_Power"}
  meas_info_list.append(full_meas_name)
  return meas_info_list
