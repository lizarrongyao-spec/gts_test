"""
A manager to handle the global station drivers.
"""
from cte_test.common.communication import adb
from cte_test.common.dut import android
from cte_test.common.lib.logging import log_dispatcher
from station_build_lib import rf_builder
from station_drivers.cmp180.cmp180_base import Cmp180
from station_drivers import rz1800
from typing import Union
from utilities import toolkits
import os
# import platform
import station_build_lib
import time
import timeit

class DriverManager:
  """driver_manager"""

  def __init__(self, config_dict: dict):
    """
    Initializes the DriverManager with a configuration dictionary.

    Args:
      config_dict: A dictionary containing configuration information
    """
    self._config_dict = config_dict
    self._shared_drivers_dict = {}
    self._non_shared_drivers_dict = {}
    self._driver_setup_function_mapping_dict = {
      # 'adb_manager': self.build_adb_manager,
      # 'rf_scu': self.build_rf_scu_driver,
      # 'rf_equip': self.build_rf_equip_driver,
      'rf_shield_box': self.build_shielding_box_driver,
      # 'rf_fixture': self.build_fixture_driver,
      # 'rf_psu': self.build_power_supply_driver
    }

  @property
  def config_dict(self):
    return self._config_dict

  @property
  def shared_drivers_dict(self):
    return self._shared_drivers_dict

  @property
  def non_shared_drivers_dict(self):
    return self._non_shared_drivers_dict

  def driver_setup(self, test_data, driver_name: str, shared: bool = True):
    """
    driver setup handler

    Args:
      test_data: Test data which describes testing.
      driver_name:The name of the driver to be set up.
      shared (bool): Whether the driver should be shared across multiple slots.
    """
    if shared:
      if self._shared_drivers_dict.get(driver_name) is None:
        setup_function = self._driver_setup_function_mapping_dict[driver_name]
        driver = setup_function(test_data)
        self._shared_drivers_dict[driver_name] = driver
      return self._shared_drivers_dict[driver_name]
    else:
      if test_data:
        slot = test_data.async_dut_index.strip()
        if slot not in self._non_shared_drivers_dict:
          self._non_shared_drivers_dict[slot] = {}
        if self._non_shared_drivers_dict[slot].get(driver_name) is None:
          setup_function = self._driver_setup_function_mapping_dict[driver_name]
          driver = setup_function(test_data)
          self._non_shared_drivers_dict[slot][driver_name] = driver
        return self._non_shared_drivers_dict[slot][driver_name]
      else:
        raise ValueError(
          'Need to get test_data before setup non_shared_drivers')

  def teardown_shared_drivers(self, logger) -> None:
    """
    Teardown shared drivers

    Args:
      test_data:  Test data which describes testing
    """
    for driver_type in list(self._shared_drivers_dict.keys()):
      if driver_type in ['adb_manager']:
        driver = self._shared_drivers_dict[driver_type]
      else:
        driver = self._shared_drivers_dict.pop(driver_type)
      if driver is not None:
        # pylint: disable=broad-except
        try:
          if hasattr(driver, 'teardown') and callable(driver.teardown):
            driver.teardown()
          if driver_type in ['adb_manager']:
            if (driver.tcpip_enabled and station_build_lib.config_yaml_dict.get(
                'aow_loop_test_without_reset', False)):
              logger.info(f'Skip resetting shared driver {driver_type}: '
                          f'because aow_loop_test_without_reset is True in '
                          f'AOW mode')
            else:
              if hasattr(driver, 'reset') and callable(driver.reset):
                driver.reset()
        except Exception as e:
          logger.error(
            f'Error during teardown/reset of shared driver {driver_type}: {e}'
          )
          continue

  def teardown_non_shared_drivers(self, test_data) -> None:
    """
    Teardown non-shared drivers of specificied slot

    Args:
      test_data:  Test data which describes testing
    """
    test_logger = toolkits.get_test_loggers(test_data)
    slot = test_data.async_dut_index.strip()

    if slot in self._non_shared_drivers_dict:  # Check if the slot exists
      for driver_type in list(self._non_shared_drivers_dict[slot].keys()):
        driver = self._non_shared_drivers_dict[slot][driver_type]
        self._non_shared_drivers_dict[slot].pop(driver_type)
        if driver is not None:
          # pylint: disable=broad-except
          try:
            if hasattr(driver, 'teardown') and callable(driver.teardown):
              driver.teardown()
          except Exception as e:
            test_logger.error(
              f'Error during teardown of driver'
              f' {driver_type} for slot {slot}: {e}'
            )
            continue

  def build_driver(
      self,
      test_data,
      driver_name: str,
      shared: bool,
      config_name: Union[str, None] = None,
  ) -> None:
    """Wrapper function to build driver instance and save in test_data.

    Args:
      test_data: Test data which describes testing
      driver_name: The name of the driver to be set up.
      shared: Whether the driver should be shared across multiple slots.
      config_name: Specific session for driver configuration.
    """
    if config_name in station_build_lib.config_yaml_dict:
      test_data.state[driver_name] = self.driver_setup(
        test_data=test_data, driver_name=driver_name, shared=shared
      )

  def build_shielding_box_driver(self, test_data):
    """
    Builds and initializes the shielding box driver

    Args:
      test_data:  Test data which describes testing
    """
    test_logger = toolkits.get_test_loggers(test_data)
    driver_name = 'rf_shield_box'
    using = None
    turn_table, switch = None, None
    try:
      print('Building shielding box driver...')
      using = self.config_dict[f'{driver_name}_using']
      config_data = self.config_dict[using]
      if using is None:
        return
      print("using_config_data:", config_data)

      if using == 'rz1800':
        print('rz1800 setup')
        test_logger.info(
          'Starting setup %s driver by config: %s', driver_name, using
        )
        # pylint: disable=import-outside-toplevel
        if not test_data.state or 'rz1800' not in test_data.state:
          turn_table, switch = rz1800.setup(
            config_data=config_data,
            logger=test_logger
          )
        
        print("rz1800 setup done")
        if turn_table and switch:
          test_data.state['rz1800_turntable'] = turn_table
          test_data.state['rz1800_switch'] = switch

      else:
        raise NotImplementedError(f'{driver_name}:{using} is not supported.')

      test_logger.info(
        'Successfully setup %s driver by config: %s', driver_name, using
      )


    except Exception as error:
      test_logger.error(
        'Failed to setup %s driver by config: %s', driver_name, using
      )
      raise IOError(f'{driver_name} setup error: {error}') from error