"""Test phase method argument parser for LTE tests."""
from typing import Dict
from cte_test.common.lib.toolkit.rf import defines as rf
from cte_test.common.lib.toolkit.rf.gnss import defines as gnss
from station_build_lib import rf_builder
import station_build_lib

class GnssVerifyArgs(object):
  """Gnss verify test arguments.
  """

  def __init__(self, args: Dict[str, str], **kwargs):
    # pylint: disable=unused-argument
    self.sku_list = args.get('sku', '').replace(
      '[', '').replace(']', '').split(',')
    self.technology = rf.Technology.GNSS
    self.system = gnss.Constellation[args['system']]
    self.band = args['band']
    self.measured_frequency = float(args['measured_frequency'])
    self.rx_power_level = float(args['rx_power_level'])
    self.tx_measurements = self.get_measurements_to_test(args, test_type='tx')
    self.rx_measurements = self.get_measurements_to_test(args, test_type='rx')
    self.ant = args['prx_ant']
    self.rx_rf_paths = args.get('rx_rf_paths', 'PRX').upper()
    self.prx_ant = args.get('prx_ant', None)
    self.drx_ant = args.get('drx_ant', None)

    self.equip_port = rf_builder.rf_connector_map_manager.query(
      queried_value='instrument_connector',
      technology=self.technology.name,
      band=self.band,
      antenna_connector=self.ant
    )
    self.external_attenuation = int(args.get('external_attenuation', 40))
    self.dl_frequency = gnss.get_downlink_frequency(
      gnss.Constellation.GPS, gnss.Band[self.band]
    )


  @property
  def is_rx_being_measured(self):
    return bool(self.rx_measurements)

  @property
  def is_tx_being_measured(self):
    return bool(self.tx_measurements)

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

  def get_measurements_to_test(self, args, test_type):
    all_measurements_to_test = {}
    if test_type.lower() == 'tx':
      # meas_items_list = args['tx_measurements'].split(',')
      meas_items_list = []
    elif test_type.lower() == 'rx':
      meas_items_list = args['rx_measurements'].split(',')
    else:
      meas_items_list = []
    for meas_type in meas_items_list:
      all_measurements_to_test[meas_type] = args[meas_type].split(',')
    return all_measurements_to_test

  @property
  def gnss_measurement_names(self):
    """Get list of all gnss measurement names.

    Used when building test phase measurement names and limits.

    Returns:
      List of all gnss measurement names.
    """
    meas_names = []
    if self.rx_measurements:
      for meas_name_list in list(self.rx_measurements.values()):
        for meas_name in meas_name_list:
          meas_names.append(meas_name)
    return meas_names

  def build_phase_name(self):
    phase_name = f'{self.system.name}_' \
                 f'{self.band}_' \
                 f'F{self.measured_frequency}_' \
                 f'{self.ant}_' \
                 f'{self.rx_power_level}_rx_quality'

    phase_name = self.insert_sku_into_name(phase_name)

    return phase_name

  def build_gnss_measurement_full_name(self, meas_name):
    measurement_full_name = f'{self.system.name}_' \
                            f'{self.band}_' \
                            f'F{self.measured_frequency}_' \
                            f'{self.ant}_' \
                            f'{self.rx_power_level}_' \
                            f'{meas_name}'

    measurement_full_name = self.insert_sku_into_name(measurement_full_name)

    return measurement_full_name

  def build_rx_measurement_full_names(self):
    """Build Gnss measurement full name.

    Returns:
      List of measurements full name and short name.
    """
    meas_info_list = []
    for meas_name in self.gnss_measurement_names:
      full_meas_name = self.build_gnss_measurement_full_name(meas_name)
      meas_info = {
        'key_name': meas_name,
        'full_name': full_meas_name,
      }
      meas_info_list.append(meas_info)
    return meas_info_list

  def insert_sku_into_name(self, name):
    if station_build_lib.config_yaml_dict.get('build_phase_by_sku',
                                              False) and self.sku_list:
      name = '_'.join(sorted(self.sku_list)) + '_' + name
    return name
