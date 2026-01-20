"""Dragonfly base phase name generator."""
from typing import Dict, Tuple, List, Union
from cte_test.common.lib.toolkit.rf import defines as rf
from station_build_lib.parser import lte_arg_parser
from station_build_lib.parser import nr5g_sub6_arg_parser
from station_build_lib.parser import mmw_arg_parser
from station_build_lib.parser import wcdma_arg_parser
from station_build_lib.parser import gsm_arg_parser
from station_build_lib.parser import gnss_arg_parser
from station_build_lib.parser import nb_iot_arg_parser
from station_build_lib.parser import alcedo_rf_cal_arg_parser
from station_build_lib import rf_builder
from cte_test.rf.test_phases.wbt_brcm import wifi_v2
from utilities import toolkits
import os
import station_build_lib


def phase_info_gen(method_name: str,
                   method_args: Union[str, Dict[str, str]],
                   phase_gen_params: Dict[str, str]) -> Union[
  str, Tuple[str, List]]:
  """Generates the phase names based on given information.

  Args:
    method_name: name of function for this phase.
    method_args: all of the argument that would use for function of the phase.
    phase_gen_params: parameter that used to generate a phase.
  Returns:
    The phase name for each phase or a tuple include the phase name and the
    keys of phase generation parameter we want to join into method_params.
  """
  phase_name = None
  # method_args could bee the empty string
  if method_args == '':
    method_args = {}
  # append 'phase_generation_params' into 'method_params'
  if isinstance(phase_gen_params, dict):
    method_args.update(phase_gen_params)
  if 'original_phase_plan' in method_args:
    original_phase_plan = os.path.abspath(method_args['original_phase_plan'])
    row_number = method_args['row_number_in_original_phase_plan']
    log_info_base = f'generate phase from {original_phase_plan} ' \
                    f'row_{row_number}'
  else:
    original_phase_plan = station_build_lib.config_yaml_dict['phase_plan']
    log_info_base = f'generate phase from {original_phase_plan}'
  try:
    # acquire the second token of 'method' as the prefix of the phase name
    tech = method_name.split('.')[-2].upper()
    if tech.startswith('NR5G') and len(tech) > 4:
      tech = tech.replace('NR5G', 'NR5G_')
    if tech.startswith('NBIOT'):
      tech = tech.replace('NB', 'NB_')
    if tech.startswith(rf.Technology.BT.name):
      tech = rf.Technology.BT.name
    elif tech.startswith(rf.Technology.WIFI.name):
      tech = rf.Technology.WIFI.name
    elif tech.startswith(rf.Technology.THREAD.name):
      tech = rf.Technology.THREAD.name
    func_name = method_name.split('.')[-1]

    if tech == 'ALCEDORFCAL':
      args = alcedo_rf_cal_arg_parser.AlcedoRfCalArgs(
        args=method_args, func_name=func_name)
      phase_name = args.build_phase_name()
    elif func_name in [
      'instrument_init', 'instrument_teardown', 'dut_init', 'dut_teardown',
      'open', 'close', 'nv_sideload', "instrument_disconnect", "dut_disconnect"
    ]:
      if tech in rf.Technology:
        phase_name = f'{tech}_{func_name}'
      else:
        phase_name = func_name
    elif func_name == 'cal_data_check':
      sku = method_args.get('sku')
      if sku:
        phase_name = f'{func_name}_{sku}'
      else:
        phase_name = func_name
    elif func_name == 'switch_lmet':
      state = method_args.get('state')
      if state in ['0', '1']:
        if tech in rf.Technology:
          on_off = 'on' if state == '1' else 'off'
          phase_name = f'{tech}_{func_name}_{on_off}'
    elif func_name in ('fr2_ific_loopback', 'fr2_get_temp'):
      if tech in rf.Technology:
        phase_name = f'{tech}_{func_name}'
    elif tech in ['COMMON']:
      phase_name = func_name
      if 'params' in method_args:
        params_dict = toolkits.str_to_dict(method_args['params'])
        if params_dict.get('phase_name') is not None:
          phase_name = params_dict['phase_name']
    elif tech == rf.Technology.LTE:
      if 'verify' in func_name:
        args = lte_arg_parser.LteVerifyArgs(
          args=method_args, rf_channel_map=rf_builder.RF_CHANNELS_MAP
        )
        phase_name = args.build_phase_name()
    elif tech == rf.Technology.NR5G_SUB6:
      if 'verify' in func_name:
        args = nr5g_sub6_arg_parser.Nr5gSub6VerifyArgs(
          args=method_args, rf_channel_map=rf_builder.RF_CHANNELS_MAP
        )
        phase_name = args.build_phase_name()
    elif tech == rf.Technology.NR5G_MMW:
      if 'verify' in func_name:
        args = mmw_arg_parser.Nr5gMmWaveVerifyArgs(
          args=method_args, rf_channel_map=rf_builder.RF_CHANNELS_MAP
        )
        phase_name = args.build_phase_name()
    elif tech == rf.Technology.WCDMA:
      if 'verify' in func_name:
        args = wcdma_arg_parser.WcdmaVerifyArgs(
          args=method_args, rf_channel_map=rf_builder.RF_CHANNELS_MAP
        )
        phase_name = args.build_phase_name()
    elif tech == rf.Technology.GSM:
      if 'list_mode_verify' in func_name:
        phase_name = method_args['phase_name']
      elif 'verify' in func_name:
        args = gsm_arg_parser.GsmVerifyArgs(
          args=method_args, rf_channel_map=rf_builder.RF_CHANNELS_MAP
        )
        phase_name = args.build_phase_name()
    elif tech == rf.Technology.NB_IOT:
      if 'list_mode_verify' in func_name:
        phase_name = method_args['phase_name']
      elif 'verify' in func_name:
        args = nb_iot_arg_parser.NbIoTVerifyArgs(
          args=method_args, rf_channel_map=rf_builder.RF_CHANNELS_MAP
        )
        phase_name = args.build_phase_name()
    elif tech == rf.Technology.GNSS:
      if 'verify' in func_name:
        args = gnss_arg_parser.GnssVerifyArgs(args=method_args)
        phase_name = args.build_phase_name()
    elif tech == rf.Technology.WIFI:
      if (method_name not in wifi_v2.WIFI_TX_MEAS_METHODS):
        wifi_v2.WIFI_TX_MEAS_METHODS.append(method_name)
      if 'list_mode_verify' in func_name:
        phase_name = method_args['phase_name']
      elif 'verify' in func_name:
        phase_name, _ = wifi_v2.WIFITestV2.phase_info_gen(method_name, method_args, phase_gen_params)

    if phase_name is None:
      raise NotImplementedError(
        f'Function {func_name} phase_info_gen not implemented.'
      )
  except Exception as error:
    station_build_lib.build_logger.info('Fail %s', log_info_base)
    station_build_lib.build_logger.info(str(error))
    raise

  station_build_lib.build_logger.info('Success %s: %s',
                                      log_info_base, phase_name)
  print(phase_name)
  return phase_name, list(phase_gen_params.keys())
