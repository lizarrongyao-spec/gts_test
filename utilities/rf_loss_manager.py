"""
A tool to handle RF loss files.
Users can filter dataframes based on conditions and retrieve the queried values.
"""
from typing import Union
import numpy as np
import os
import pandas as pd
import re

pd.set_option('display.width', 0)


class RFLossManager:
  """rf_loss_manager"""

  def __init__(self,
               rf_connector_map_manager,
               folder_path: str,
               loss_offset_file: Union[str, None] = None,
               file_name_pattern: Union[str, None] = None,
               build_cache: bool = True):
    """Initializes the RFLossManager.

    Args:
        rf_connector_map_manager: used to mapping with instrument_connector
        folder_path: The path to the root folder containing RF loss files
        loss_offset_file: used to build loss_offset_df
        file_name_pattern: used to find the matching file to build the df
        build_cache: If True, builds an in-memory cache for faster query
    """
    self._df_encoding = 'utf-8'
    self._df_float_precision = 'high'

    self._rf_connector_map_manager = rf_connector_map_manager

    self._folder_path = os.path.abspath(folder_path)
    self._loss_offset_file = loss_offset_file

    self._file_name_pattern = file_name_pattern

    self._df = self._build_df()
    self._loss_offset_df = self._build_loss_offset_df()

    self._updated_loss_df_list = []
    self._build_cache = build_cache
    self._query_cache = {}
    self._offset_status = {}

  def check_offset_mismatch(self, df):
    """
    Checks the mismatches in NA/non-NA values between 'loss_value' and
    'loss_value_offset' columns, but allows all 'loss_value_offset' to be NA.
    """
    loss_value_na = df['loss_value'].isna()
    loss_value_offset_na = df['loss_value_offset'].isna()

    filtration = (loss_value_na != loss_value_offset_na) & (
      ~loss_value_offset_na.all())

    return df[filtration]

  def _build_df(self):
    """
    Build a DataFrame by concatenating CSV files from a specified folder
    """
    df_list = []
    for file_name in os.listdir(self._folder_path):
      if ('.csv' in os.path.splitext(file_name)) and (
          file_name != self._loss_offset_file) and (
          re.match(
            self._file_name_pattern,
            file_name
          ) if self._file_name_pattern is not None else True):
        file_path = os.path.join(self._folder_path, file_name)

        with open(file_path, 'r', encoding=self._df_encoding) as f:
          first_line = f.readline().rstrip()
        skiprows = [0] if 'calibration_' in first_line else None
        df = pd.read_csv(
          file_path,
          float_precision=self._df_float_precision,
          skiprows=skiprows,
          encoding=self._df_encoding
        )

        df['file_columns'] = ','.join(df.columns)
        df['file_name'] = file_name

        df_list.append(df)

    if df_list:
      concatenated_df = pd.concat(df_list, axis=0, ignore_index=True)

      if 'instrument_connector' in concatenated_df:
        concatenated_df.drop('instrument_connector', axis=1, inplace=True)

      concatenated_df.fillna('', inplace=True)

      intersection_column_list = list(
        set(concatenated_df.columns).intersection(
          set(self._rf_connector_map_manager.df.columns)))

      be_merged_df = self._rf_connector_map_manager.df[
        intersection_column_list + ['instrument_connector']
        ]

      be_merged_df = be_merged_df.drop_duplicates(keep='first')

      merged_df = pd.merge(
        concatenated_df,
        be_merged_df,
        on=intersection_column_list,
        how='left'
      ).drop_duplicates(keep='first')

      merged_df.fillna('', inplace=True)

      merged_df['center_freq'] = merged_df['center_freq'].astype(float)
      merged_df['loss_value'] = merged_df['loss_value'].astype(float)

      return merged_df
    else:
      raise FileNotFoundError(f'No CSV files found in {self._folder_path}')

  @property
  def df(self):
    return self._df

  def _build_loss_offset_df(self):
    """ Reads and processes a loss offset DataFrame from a CSV file."""
    if self._loss_offset_file is None:
      return None

    offset_df = pd.read_csv(
      os.path.join(self._folder_path, self._loss_offset_file),
      float_precision=self._df_float_precision,
      encoding=self._df_encoding
    )

    offset_df['file_columns'] = ','.join(offset_df.columns)
    offset_df['file_name'] = self._loss_offset_file
    offset_df['center_freq'] = offset_df['center_freq'].astype(float)
    offset_df['loss_value'] = offset_df['loss_value'].astype(float)
    offset_df.fillna('', inplace=True)

    if offset_df.empty is True:
      return None
    else:
      return offset_df

  def update_loss_by_loss_offset(self, loss_file):
    """Updates loss values by applying offsets."""
    if self._offset_status.get(loss_file, False) is True:
      return

    if self._loss_offset_df is not None:
      filtration = self._df['file_name'] == loss_file
      loss_file_df = self._df[filtration]

      loss_file_df_file_column_list = loss_file_df['file_columns'].iloc[
        0].split(',')

      loss_offset_df_file_column_list = \
        self._loss_offset_df['file_columns'].iloc[0].split(',')

      column_list = list(set(loss_file_df_file_column_list).intersection(
        set(loss_offset_df_file_column_list))
      )

      column_list.remove('loss_value')

      merged_with_offset_df = pd.merge(
        loss_file_df,
        self._loss_offset_df,
        on=column_list,
        how='outer',
        suffixes=('', '_offset')
      )

      column_list.remove('center_freq')

      mismatch_df = merged_with_offset_df.groupby(column_list).apply(
        self.check_offset_mismatch
      )

      if mismatch_df.empty is False:
        column_list.extend(['center_freq', 'loss_value', 'loss_value_offset'])
        mismatch_df = mismatch_df[column_list]
        mismatch_df.reset_index(drop=True, inplace=True)
        raise ValueError(
          f'Found mismatch in '
          f'{loss_file} and {self._loss_offset_file}:\n{mismatch_df}'
        )
      else:
        merged_with_offset_df['loss_value_offset'] = merged_with_offset_df[
          'loss_value_offset'].fillna(0)
        merged_with_offset_df['loss_value'] += merged_with_offset_df[
          'loss_value_offset']
        del merged_with_offset_df['loss_value_offset']
        self._df = merged_with_offset_df[loss_file_df.columns]
        if self._build_cache is True:
          self._offset_status[loss_file] = True

  def query(self, **kwargs) -> pd.DataFrame:
    """
    Return a filtered DataFrame based on the provided query conditions.

    Args:
        **kwargs: Key-value pairs representing the query conditions.
                  Keys should be column names, and values can be single values
                  or comma-separated strings representing multiple values.

    Returns:
        pd.DataFrame: The filtered DataFrame.
    """
    condition_dict = kwargs
    query_arg = frozenset(condition_dict.items())

    if (self._build_cache) and (query_arg in self._query_cache):
      return self._query_cache[query_arg]
    filtration = None
    for column, value in condition_dict.items():
      value_list = value.split(',') if isinstance(value, str) else [value]
      if column in self.df.columns:
        if filtration is None:
          filtration = self.df[column].isin(value_list)
        else:
          filtration &= self.df[column].isin(value_list)
      else:
        file_path = os.path.join(self._folder_path,
                                 condition_dict['file_name'])
        raise ValueError(f'Column:[{column}] is not found in '
                         f'{file_path}\n'
                         f'The conditions should be set from '
                         f'{list(self.df.columns)}')
    queried_table = self.df[filtration].drop_duplicates(keep='first')
    if self._build_cache is True:
      self._query_cache[query_arg] = queried_table
    return queried_table

  def write_updated_loss(self, file_name: str, first_line_info: str = ''):
    """Writes the updated loss data to a CSV file.

    Args:
      file_name: The name of the CSV file.
      first_line_info: Optional string to write as the first line of the file.
    """
    if len(self._updated_loss_df_list) == 0:
      return
    try:
      updated_loss_df = pd.concat(self._updated_loss_df_list, axis=0)

      filtration = self.df['file_name'] == file_name
      file_name_df = self.df[filtration]
      if file_name_df.empty is False:
        column_list = file_name_df['file_columns'].iloc[0].split(',')
        file_name_df = file_name_df[column_list]
        updated_loss_df = pd.concat([file_name_df, updated_loss_df], axis=0)

      updated_loss_df.reset_index(drop=True, inplace=True)
      column_list = list(updated_loss_df.columns)
      column_list.remove('loss_value')
      updated_loss_df = updated_loss_df.drop_duplicates(
        subset=column_list, keep='last')

      updated_loss_df.sort_values(by=column_list, ascending=True, inplace=True)
      updated_loss_df.reset_index(drop=True, inplace=True)

      file_path = os.path.join(self._folder_path, file_name)

      if first_line_info != '':
        with open(file_path, 'w', encoding='utf-8') as f:
          f.write(f'{first_line_info}\n')
        mode = 'a'
      else:
        mode = 'w'
      updated_loss_df.to_csv(file_path, float_format='%.5f',
                             index=False, mode=mode)

    except Exception as err:
      raise ValueError(f'Failed to write updated loss: {err}') from err

  def calibrated_loss_calculation(self, assigned_loss_table, golden_value,
                                  measured_value, measured_freq):
    """Calculates the calibrated loss value.

        Args:
          assigned_loss_table: DataFrame containing the assigned loss data df.
          golden_value: The golden value.
          measured_value: The measured value.
          measured_freq: The measured frequency.
        """
    calibrated_loss = None
    if isinstance(measured_value, float):
      assigned_loss_table.sort_values(by=['center_freq'],
                                      ascending=True, inplace=True)
      freq_array = assigned_loss_table['center_freq'].values
      loss_array = assigned_loss_table['loss_value'].values
      current_loss = float(np.interp(measured_freq, freq_array, loss_array))
      calibrated_loss = round((golden_value - measured_value + current_loss), 2)
      column_list = assigned_loss_table['file_columns'].iloc[0].split(',')
      updated_loss_table = assigned_loss_table[column_list].iloc[[0]]
      updated_loss_table['center_freq'] = measured_freq
      updated_loss_table['loss_value'] = calibrated_loss
      self._updated_loss_df_list.append(updated_loss_table)
    return calibrated_loss

  def check_loss_file_exists(self, loss_file):
    """Checks if a loss file exists in the specified folder."""
    file_path = os.path.join(self._folder_path, loss_file)
    if not os.path.exists(file_path):
      raise FileNotFoundError(f'{file_path} does not exist')

  def initiate(self):
    """
    Rebuilding the DataFrame and clearing variables.
    """
    self._df = self._build_df()
    self._updated_loss_df_list = []
    self._query_cache = {}
    self._offset_status = {}


if __name__ == '__main__':
  # pylint: disable=ungrouped-imports
  from utilities.rf_connector_map_manager import RFConnectorMapManager
  import time

  example_loss_root = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    'config',
    'path_loss'
  )

  example_loss_file = 'station_loss_0-0.csv'

  example_station_loss_offset_file = 'station_loss_offset.csv'

  example_build_cache = True

  example_rf_connector_map_file_path = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    'config',
    'rf_connector_map',
    'rf_connector_map.csv',
  )

  example_rf_connector_map_manager = RFConnectorMapManager(
    file_path=example_rf_connector_map_file_path
  )

  example_file_name_pattern = None

  example_rf_loss_manager = RFLossManager(
    rf_connector_map_manager=example_rf_connector_map_manager,
    folder_path=example_loss_root,
    loss_offset_file=example_station_loss_offset_file,
    file_name_pattern=example_file_name_pattern,
    build_cache=example_build_cache,
  )

  all_loops = 2

  if example_loss_file is not None:
    for loop in range(all_loops):
      example_rf_loss_manager.update_loss_by_loss_offset(
        loss_file=example_loss_file
      )

  for loop in range(all_loops):
    start_time = time.time()
    technology_loss_table = example_rf_loss_manager.query(
      file_name=example_loss_file,
      technology='LTE',
    )
    query_time = time.time() - start_time
    print(f'loop_{loop + 1} query_time: {query_time}s')
    print(f'technology_loss_table: \n{technology_loss_table}')
    print(30 * '=')
