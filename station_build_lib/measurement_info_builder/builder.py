"""Dragonfly HelloWorld measurement name generator"""
from mars.context import station
from station_build_lib import build_logger
from station_build_lib import rf_builder
from station_build_lib.parser import gnss_arg_parser
from station_build_lib.parser import gsm_arg_parser
from station_build_lib.parser import lte_arg_parser
from station_build_lib.parser import mmw_arg_parser
from station_build_lib.parser import nb_iot_arg_parser
from station_build_lib.parser import nr5g_sub6_arg_parser
from station_build_lib.parser import wcdma_arg_parser
from typing import Dict, List
import copy
import os
import re
import station_build_lib
from station_build_lib.measurement_info_builder import rf_builder as p25_builder


def gsm_list_mode_gen(method_args: Dict[str, str]) -> List[Dict[str, str]]:
  """Generates the GSM measurement info list for given phase for example.

  Args:
    method_args: method arguments in the phase.

  Returns:
    All of the measurement info in given phase.
  """
  meas_info_list = []
  if ',' in method_args['band']:
    band_list = method_args['band'].split(',')
  else:
    band_list = [method_args['band']]
  if ',' in method_args['channel']:
    channel_list = method_args['channel'].split(',')
  else:
    channel_list = [method_args['channel']]
  new_method_args = copy.deepcopy(method_args)
  for band in band_list:
    for channel in channel_list:
      new_method_args['band'] = band
      new_method_args['channel'] = channel
      args = gsm_arg_parser.GsmVerifyArgs(
        args=new_method_args,
        rf_channel_map=rf_builder.RF_CHANNELS_MAP
      )
      list_mode_meas_info = []
      if hasattr(args, 'tx_measurements') and args.tx_measurements:
        list_mode_meas_info.extend(args.build_tx_measurement_full_names(
          is_list_mode=True
        ))
        meas_info_list.extend(args.build_tx_measurement_full_names(
          is_list_mode=True
        ))
      if hasattr(args, 'rx_measurements') and args.rx_measurements:
        list_mode_meas_info.extend(args.build_rx_measurement_full_names(
          is_list_mode=True
        ))
        meas_info_list.extend(args.build_rx_measurement_full_names(
          is_list_mode=True
        ))
      args.set_list_mode_meas_info(
        key=method_args['phase_name'] + f'_{band}_{channel}',
        values=[
          meas_info['full_name'] for meas_info in list_mode_meas_info
        ]
      )
  return meas_info_list


def ntn_list_mode_gen(method_args: Dict[str, str]) -> List[Dict[str, str]]:
  """Generates the NTN measurement info list for given phase for example.

  Args:
    method_args: method arguments in the phase.

  Returns:
    All of the measurement info in given phase.
  """
  meas_info_list = []
  if ',' in method_args['band']:
    band_list = method_args['band'].split(',')
  else:
    band_list = [method_args['band']]
  if ',' in method_args['channel']:
    channel_list = method_args['channel'].split(',')
  else:
    channel_list = [method_args['channel']]
  if ',' in method_args['tx_power_dbm']:
    tx_power_dbm_list = method_args['tx_power_dbm'].split(',')
    tx_sci_list = method_args['tx_subcarrier_indication'].split(',')
    tx_mcs_list = method_args['tx_mcs'].split(',')
  else:
    tx_power_dbm_list = [method_args['tx_power_dbm']]
    tx_sci_list = [method_args['tx_subcarrier_indication']]
    tx_mcs_list = [method_args['tx_mcs']]
  new_method_args = copy.deepcopy(method_args)
  for band in band_list:
    for channel in channel_list:
      max_tx_power_num = len(tx_power_dbm_list)
      for index in range(0, max_tx_power_num):
        new_method_args['band'] = band
        new_method_args['channel'] = channel
        new_method_args['tx_power_dbm'] = tx_power_dbm_list[index]
        new_method_args['tx_subcarrier_indication'] = tx_sci_list[index]
        new_method_args['tx_mcs'] = tx_mcs_list[index]
        args = nb_iot_arg_parser.NbIoTVerifyArgs(
          args=new_method_args,
          rf_channel_map=rf_builder.RF_CHANNELS_MAP
        )
        list_mode_meas_info = []
        if hasattr(args, 'tx_measurements') and args.tx_measurements:
          list_mode_meas_info.extend(args.build_tx_measurement_full_names(
            is_list_mode=True
          ))
          meas_info_list.extend(args.build_tx_measurement_full_names(
            is_list_mode=True
          ))
        # rx segment
        if (
            index == (max_tx_power_num - 1) and
            hasattr(args, 'rx_measurements') and
            args.rx_measurements
        ):
          list_mode_meas_info.extend(args.build_rx_measurement_full_names(
            is_list_mode=True
          ))
          meas_info_list.extend(args.build_rx_measurement_full_names(
            is_list_mode=True
          ))
        args.set_list_mode_meas_info(
          key=method_args['phase_name'] +
              f'_{band}_{channel}_{tx_power_dbm_list[index]}',
          values=[
            meas_info['full_name'] for meas_info in list_mode_meas_info
          ]
        )
  return meas_info_list


def meas_info_gen(
    phase_name: str,
    method_name: str,
    method_args: Dict[str, str],
    phase_gen_params: Dict[str, str]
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
  # pylint: disable=unused-argument
  meas_info_list = []
  if 'original_phase_plan' in method_args:
    original_phase_plan = os.path.abspath(method_args['original_phase_plan'])
    row_number = method_args['row_number_in_original_phase_plan']
    log_info_base = f'generate meas_info_list from {original_phase_plan} ' \
                    f'row_{row_number}'
  else:
    original_phase_plan = station_build_lib.config_yaml_dict['phase_plan']
    log_info_base = f'generate meas_info_list from {original_phase_plan}'

  # Determine the test type
  test_type = ''
  if 'tx_measurements' in method_args:
    test_type = 'TX'
  if 'rx_measurements' in method_args:
    test_type += 'RX' if test_type else 'RX'

  if station.config.station_mode.lower() == 'calibration':
    tx_measurement_list = method_args.get(
      'tx_measurements', '').upper().split(',')
    rx_measurement_list = method_args.get(
      'rx_measurements', '').upper().split(',')
    if ('POWER' in tx_measurement_list) or ('POWER' in rx_measurement_list):
      method_args['tx_measurements'] = \
        'POWER' if 'POWER' in tx_measurement_list else ''
      method_args['rx_measurements'] = \
        'POWER' if 'POWER' in rx_measurement_list else ''
    if 'SIGNAL_TO_NOISE' in rx_measurement_list:
      method_args['rx_measurements'] = 'SIGNAL_TO_NOISE'

  try:
    arg_parsers = {
      'Lte.tx_verify': lte_arg_parser.LteVerifyArgs,
      'Lte.rx_verify': lte_arg_parser.LteVerifyArgs,
      'Lte.rx_verify_v9': lte_arg_parser.LteVerifyArgs,
      'Nr5gSub6.tx_verify': nr5g_sub6_arg_parser.Nr5gSub6VerifyArgs,
      'Nr5gSub6.rx_verify': nr5g_sub6_arg_parser.Nr5gSub6VerifyArgs,
      'Nr5gMmw.tx_verify': mmw_arg_parser.Nr5gMmWaveVerifyArgs,
      'Nr5gMmw.rx_verify': mmw_arg_parser.Nr5gMmWaveVerifyArgs,
      'Nr5gSub6.rx_verify_v9': nr5g_sub6_arg_parser.Nr5gSub6VerifyArgs,
      'Wcdma.tx_verify': wcdma_arg_parser.WcdmaVerifyArgs,
      'Wcdma.rx_verify': wcdma_arg_parser.WcdmaVerifyArgs,
      'Gsm.verify': gsm_arg_parser.GsmVerifyArgs,
      'Gnss.verify': gnss_arg_parser.GnssVerifyArgs,
      'NbIot.tx_verify': nb_iot_arg_parser.NbIoTVerifyArgs,
      'NbIot.rx_verify': nb_iot_arg_parser.NbIoTVerifyArgs,
    }
    gts_arg_parsers = {
      'Lte.gts_verify',
      'Lte.gts_verify_rx',
      'Nr5gSub6.gts_verify',
      'Nr5gSub6.gts_verify_rx',
      'NbIot.gts_verify',
      'NbIot.gts_verify_rx',
      'Gnss.gts_verify_rx'
    }

    technology = method_name.split('.')[0].upper()
    if technology == 'NR5GSUB6':
      technology = 'NR5G_SUB6'
    if method_name in arg_parsers:
      args = arg_parsers[method_name](args=method_args,
                                      rf_channel_map=rf_builder.RF_CHANNELS_MAP)
      has_tx_measurements = (hasattr(args, 'tx_measurements') \
                             and args.tx_measurements)
      has_tx_measure_using_dut = (hasattr(args, 'tx_measurements_using_dut') \
                                  and args.tx_measurements_using_dut)
      if has_tx_measurements or has_tx_measure_using_dut:
        meas_info_list.extend(args.build_tx_measurement_full_names())
      if hasattr(args, 'rx_measurements') and args.rx_measurements:
        meas_info_list.extend(args.build_rx_measurement_full_names())

      if technology in ['LTE', 'NR5G_SUB6', 'NBIOT', 'GNSS']:
        fixture_antenna_list = method_args.get('fixture_antenna').split(
          ',') if method_args.get('fixture_antenna') else []
        if fixture_antenna_list:
          new_meas_info_list = [
            {
              'key_name': f"{fixture_antenna}_{meas_info['key_name']}",
              'full_name': f"{meas_info['full_name'][:match.end()]}"
                           f'{fixture_antenna}_'
                           f"{meas_info['full_name'][match.end():]}"
            }
            for fixture_antenna in fixture_antenna_list
            for meas_info in meas_info_list
            if (match := re.search(r'_Ant\d*_', meas_info['full_name']))
          ]
          meas_info_list = new_meas_info_list

      if method_args.get('measurements') not in ['RF_PATH_LOSS', None, '']:
        measurement_list = method_args[
          'measurements'].replace(' ', '').split(',')
        meas_info_list.extend([{
          'key_name': measurement,
          'full_name': f'{phase_name}_{measurement}'
        } for measurement in measurement_list])

    elif method_name in gts_arg_parsers:
      phase_gen_params['technology'] = technology
      meas_info_list = p25_builder.meas_info_gen(
        phase_name,
        method_name,
        method_args,
        phase_gen_params,
      )

    elif 'list_mode_verify' in method_name:
      if technology == 'NBIOT':
        meas_info_list.extend(ntn_list_mode_gen(method_args=method_args))
      elif technology == 'GSM':
        meas_info_list.extend(gsm_list_mode_gen(method_args=method_args))
    elif method_args.get('measurements') not in ['RF_PATH_LOSS', None, '']:
      measurement_list = method_args['measurements'].replace(' ', '').split(',')
      meas_info_list.extend([{
        'key_name': measurement,
        'full_name': f'{phase_name}_{measurement}'
      } for measurement in measurement_list])
    else:
      # Default measurement info
      meas_info_list.append({
        'key_name': 'status',
        'full_name': f'{phase_name}_status'
      })

    build_measurement_for_retry_count = station_build_lib.config_yaml_dict.get(
      'build_measurement_for_retry_count')
    if build_measurement_for_retry_count and \
        (method_args.get('retry_if', '').upper() == 'TRUE') and \
        (int(method_args.get('max_retries', 0)) > 0):
      meas_info_list.append({
        'key_name': 'retry_count',
        'full_name': f'{phase_name}_retry_count'
      })

  except Exception as error:
    build_logger.info('Fail %s', log_info_base)
    build_logger.info(str(error))
    raise

  build_logger.info('Success %s: %s', log_info_base, meas_info_list)
  return meas_info_list
