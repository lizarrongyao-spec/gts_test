"""Test phase method argument parser for cellular tests."""
from typing import Dict
from cte_test.common.lib.toolkit.rf import defines as rf
import station_build_lib
from cte_test.rf.test_phases.cellular.args import cellular_arg_parser

def get_measurements_to_test(
    rf_direction, args, measurement_type_enum, field_name: str = 'measurements'
):
  """Get the measurement types and associated measurements to test.

  Args:
    rf_direction:  RF direction of measurements to parse.  Uplink (Tx) or
      downlink (Rx).
    args:  Test phase method arguments.
    measurement_type_enum:  The technology measurement enum type such as
      toolkit.rf.lte.defines.TxMeasurementType
    field_name:

  Examples:
    rf_direction = rf.RfDirection.UPLINK
    measurement_type_enum = lte.TxMeasurementType
    output:
      {
        POWER: ['power_dbm'],
        EVM: ['evm_pct',
      }

  Returns:
    Dictionary of measurement types and associated measurement names to test
    for each type.
  """
  all_measurements_to_test = None

  if rf_direction == rf.RfDirection.UPLINK:
    prefix = 'tx'
  elif rf_direction == rf.RfDirection.DOWNLINK:
    prefix = 'rx'
  else:
    raise ValueError(
      f'parse_measurements error: {rf_direction} is not supported.'
    )

  measurement_types = args.get(f'{prefix}_{field_name}', None)
  if measurement_types:
    all_measurements_to_test = {}
    for meas_type in measurement_types.split(','):
      measurement_names = []
      measurements_to_test = args.get(meas_type, 'ALL')
      if measurements_to_test in ['', 'ALL', None]:
        if meas_type == 'TXPDET':
          measurements_to_test = ['pdet', ]
        elif meas_type == 'TXTEMP':
          measurements_to_test = ['aim_temperature', 'if_temperature']
        else:
          measurements_to_test = measurement_type_enum[meas_type].value._fields
      else:
        measurements_to_test = measurements_to_test.split(',')
      for measurement_name in measurements_to_test:
        measurement_names.append(f'{prefix}_{measurement_name}')
      all_measurements_to_test[meas_type] = measurement_names
  return all_measurements_to_test


class CellularVerifyArgs(cellular_arg_parser.CellularVerifyArgs):
  """
  Base class for cellular verify test arguments.
  """

  def __init__(self, args: Dict[str, str], rf_channel_map=None, test_data=None):
    self.sku_list = args.get('sku').replace('[', '').replace(']', '').split(
      ',') if args.get('sku') else []
    self.technology = None
    self.band = int(args['band'])
    self.channel = args['channel']
    self.rx_rf_paths = args.get('rx_rf_paths', 'PRX').upper()
    self.rx_power_dbm = float(args.get('rx_power_dbm', '-65'))
    self.rx_sen_dbm = float(args.get('rx_sen_dbm', '-86'))
    self.tx_power_dbm = args.get('tx_power_dbm', '26')
    self.tx_ant = args.get('tx_ant', None)
    self.prx_ant = args.get('prx_ant', None)
    self.drx_ant = args.get('drx_ant', None)
    rx_sync_info = rf.RxSync[args.get('rx_sync', rf.RxSync.NO.name)]
    self.rx_sync = 1 if rx_sync_info == rf.RxSync.YES else 0
    self.rx_sync_power_dbm = float(
      args.get('rx_sync_power_dbm', self.rx_power_dbm)
    )
    self.rx_waveform = args.get('rx_waveform', 'ARB')
    self.meas_name_prefix = args.get('prefix', None)
    self.meas_name_postfix = args.get('postfix', None)
    self.rx_measurements = None
    self.tx_measurements = None
    self.tx_measurements_using_dut = None
    self.rx_measurements_using_equip = None

    self.band_range = None
    self.channel_range = None
    self.rf_channel_map = rf_channel_map
    self.test_data = test_data  # Phase test data from upper framework Mars

  @property
  def band_prefix(self):
    """Prefix in the band name such as B for LTE (example B5)."""
    return ''

  @property
  def band_name(self):
    """Band name which combines band prefix and band#.  Used in lookups."""
    return f'{self.band_prefix}{self.band}'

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
    return self.tx_power_dbm

  @property
  def is_rx_being_measured(self):
    return bool(self.rx_measurements or self.rx_measurements_using_equip)

  @property
  def is_tx_being_measured(self):
    return bool(self.tx_measurements or self.tx_measurements_using_dut)

  def is_rx_meas_on(self, measurement_type):
    """Check if an Rx measurement type is on.

    Returns:
      True if the Rx measurement type is on; otherwise, False.
    """
    return bool(
      self.rx_measurements and measurement_type in self.rx_measurements # pylint: disable=unsupported-membership-test
    )

  def is_tx_meas_on(self, measurement_type):
    """Check if a Tx measurement type is on.

    Returns:
      True if the Rx measurement type is on; otherwise, False.
    """
    return bool(
      self.tx_measurements and measurement_type in self.tx_measurements # pylint: disable=unsupported-membership-test
    )

  @property
  def tx_measurement_names(self):
    """Get list of all Tx measurement names.

    Used when building test phase measurement names and limits.

    Returns:
      List of all Tx measurement names.
    """
    meas_names = []
    if self.tx_measurements:
      for meas_name_list in list(self.tx_measurements.values()):
        for meas_name in meas_name_list:
          meas_names.append(meas_name)

    if self.tx_measurements_using_dut:
      for meas_name_list in list(self.tx_measurements_using_dut.values()):
        for meas_name in meas_name_list:
          meas_names.append(meas_name)

    return meas_names

  @property
  def rx_measurement_names(self):
    """Get list of all Rx measurement names.

    Used when building test phase measurement names and limits.

    Returns:
      List of all Rx measurement names.
    """
    meas_names = []
    if self.rx_measurements:
      for meas_name_list in list(self.rx_measurements.values()):
        for meas_name in meas_name_list:
          meas_names.append(meas_name)
    return meas_names

  def rf_path_name_translator(self, rf_path):
    """Translate CTE common RF path name to GTR RF path name.

    Args:
      rf_path:  CTE common RF path name.

    Returns:
      Translated GTR RF path name.
    """
    if rf.RfPath.get_rf_path_type_direction(rf_path) == rf.RfDirection.DOWNLINK:
      translated_rf_path = rf_path[0] + rf_path[1:].lower()
    else:
      translated_rf_path = ''
      for field in rf_path.split('_'):
        translated_rf_path = translated_rf_path + field[0] + field[1:].lower()
    return translated_rf_path

  def channel_or_frequency_in_phase_meas_name(self, direction):
    if station_build_lib.config_yaml_dict.get(
        'channel_or_frequency_in_phase_meas_name',
        'channel').lower() == 'frequency':
      if direction == 'ul':
        return f'F{round(self.ul_frequency_mhz, 3)}'
      elif direction == 'dl':
        return f'F{round(self.dl_frequency_mhz, 3)}'
    else:
      if self.technology == rf.Technology.GSM:
        return f'CH{self.channel}'

      if direction == 'ul':
        return f'CH{self.ul_channel}'
      elif direction == 'dl':
        return f'CH{self.dl_channel}'

  def insert_sku_into_name(self, name):
    if station_build_lib.config_yaml_dict.get('build_phase_by_sku',
                                              False) and self.sku_list:
      name = '_'.join(sorted(self.sku_list)) + '_' + name
    return name
