"""
A tool to handle rf_connector_map files.
This tool supports transforming list-like columns to new rows.
Users can take any given conditions to filter dataframes and get queried_value.
"""

import os
import pandas as pd
from typing import List, Union


class RFConnectorMapManager:
  """Manages and queries RF connector map data from a CSV file.

  This class provides methods to read, process, and efficiently query
  information related to RF connector mappings stored in a CSV file.
  It handles comma-separated lists in columns and offers caching for
  improved performance.
  """

  def __init__(self, file_path: str):
    """Initializes the RFConnectorMapManager.

    Args:
        file_path: The path to the RF connector map CSV file.
    """
    self._file_path = os.path.abspath(file_path)
    self._df = self._build_df(file_path=self._file_path)
    self._query_cache = {}

  @property
  def df(self):
    return self._df

  def _build_df(self, file_path: str):
    """
    Reads and processes the RF connector map CSV file into a DataFrame.
    """
    df = pd.read_csv(file_path,
                     float_precision='high',
                     encoding='utf-8')
    df.fillna('', inplace=True)  # Replace NaN values with empty strings

    # Explode comma-separated lists in columns
    for column in df.columns:
      if df[column].astype(str).str.contains(',').any():
        df[column] = df[column].astype(str).str.split(',')
        df = df.explode(column)

    # Checks whether the mutual mapping scu_path <-> fixture_antenna is unique
    if ('scu_path' in df.columns) and ('fixture_antenna' in df.columns):
      if (df.groupby('scu_path')['fixture_antenna'].nunique().max() > 1) or \
          (df.groupby('fixture_antenna')['scu_path'].nunique().max() > 1):
        raise ValueError(
          'scu_path and fixture_antenna should have unique one-to-one mapping '
          'to each other.')

    required_column_set = {'technology', 'antenna_connector', 'band', 'channel',
                           'instrument_connector', 'scu_path', 'fixture_antenna'
                           }
    added_columns_list = list(required_column_set.difference(set(df.columns)))
    if len(added_columns_list) > 0:
      df[added_columns_list] = ''

    return df

  def query(self, queried_value: str, **kwargs) -> Union[str, int, float]:
    """Returns a single queried value based on the given conditions.

    Args:
        queried_value: The column name from which to retrieve the value.
        **kwargs: Keyword arguments representing the query conditions,
                  where keys are column names and values are comma-separated
                  strings of desired values.

    Returns:
        The queried value as a string.
    """
    if queried_value not in self.df.columns:
      raise ValueError(
        f'Queried value "{queried_value}" not found in {self._file_path}. '
        f'Available columns: {list(self.df.columns)}')
    query_arg_tuple = (frozenset(kwargs.items()), queried_value,
                       Union[str, int, float])
    if query_arg_tuple in self._query_cache:
      return self._query_cache[query_arg_tuple]

    filtration = None
    for column, value in kwargs.items():
      if column in self.df.columns:
        value_list = value.split(',')
        value_list.append('')
        if filtration is None:
          filtration = self.df[column].isin(value_list)
        else:
          filtration &= self.df[column].isin(value_list)
      else:
        raise ValueError(f'Column:[{column}] is not found in '
                         f'{self._file_path}\n'
                         f'The conditions should be set from '
                         f'{list(self.df.columns)}')
    column_list = list(kwargs.keys())
    if queried_value not in column_list:
      column_list.append(queried_value)
    result_df = self.df[column_list][filtration].drop_duplicates(keep='first')

    if len(result_df) == 0:
      raise ValueError(f'Can not find {queried_value} '
                       f'from condition:{kwargs}')
    elif len(result_df) > 1:
      raise ValueError(f'Find duplicated {queried_value} '
                       f'from condition:{kwargs}')
    else:
      queried_result = result_df[queried_value].iloc[0]
      self._query_cache[query_arg_tuple] = queried_result
      return queried_result

  def query_column_values(self, queried_column: str, **kwargs) -> List:
    """Returns a list of unique values based on the conditions.

    Args:
        queried_column: The column name from which to retrieve the values.
        **kwargs: Keyword arguments representing the query conditions.

    Returns:
        A sorted list of unique values from the queried column.
    """
    if queried_column not in self.df.columns:
      raise ValueError(
        f'Queried value "{queried_column}" not found in {self._file_path}. '
        f'Available columns: {list(self.df.columns)}')
    query_arg_tuple = (frozenset(kwargs.items()), queried_column,
                       'List')
    if query_arg_tuple in self._query_cache:
      return self._query_cache[query_arg_tuple]

    filtration = None
    for column, value in kwargs.items():
      if column in list(self.df.columns):
        value_list = value.split(',')
        value_list.append('')
        if filtration is None:
          filtration = self.df[column].isin(value_list)
        else:
          filtration &= self.df[column].isin(value_list)
      else:
        raise ValueError(f'Column:[{column}] is not found in '
                         f'{self._file_path}\n'
                         f'The conditions should be set from '
                         f'{list(self.df.columns)}')
    column_list = list(kwargs.keys())
    if queried_column not in column_list:
      column_list.append(queried_column)
    result_df = self.df[column_list][filtration].drop_duplicates(keep='first')

    if len(result_df) == 0:
      raise ValueError(f'Can not find {queried_column} from condition:{kwargs}')

    queried_result = sorted(result_df[queried_column].unique())
    self._query_cache[query_arg_tuple] = queried_result
    return queried_result

  def query_table(self, **kwargs) -> pd.DataFrame:
    """
    Return a filtered DataFrame based on the provided query conditions.

    Args:
        **kwargs: Key-value pairs representing the query conditions.
                  Keys should be column names, and values can be single values
                  or comma-separated strings representing multiple values.

    Returns:
        pd.DataFrame: The filtered DataFrame.
    """
    query_arg_tuple = frozenset(kwargs.items())
    if query_arg_tuple in self._query_cache:
      return self._query_cache[query_arg_tuple]

    filtration = None
    for column, value in kwargs.items():
      if column in list(self.df.columns):
        value_list = value.split(',')
        value_list.append('')
        if filtration is None:
          filtration = self.df[column].isin(value_list)
        else:
          filtration &= self.df[column].isin(value_list)
      else:
        raise ValueError(f'Column:[{column}] is not found in '
                         f'{self._file_path}\n'
                         f'The conditions should be set from '
                         f'{list(self.df.columns)}')

    result_df = self.df[filtration].drop_duplicates(keep='first')
    if len(result_df) == 0:
      raise ValueError(f'Can not find table from condition:{kwargs}')

    self._query_cache[query_arg_tuple] = result_df

    return result_df


if __name__ == '__main__':
  import time

  example_rf_connector_map_file_path = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    'config',
    'rf_connector_map',
    'rf_connector_map.csv'
  )
  rf_connector_map_manager = RFConnectorMapManager(
    file_path=example_rf_connector_map_file_path
  )

  all_loops = 2
  for loop in range(all_loops):
    start_time = time.time()
    instrument_connector = rf_connector_map_manager.query(
      queried_value='instrument_connector',
      technology='LTE',
      band='B5',
      channel='L',
      antenna_connector='Ant0'
    )
    query_time = time.time() - start_time
    print(f'loop_{loop + 1} query_time: {query_time}s')
    print(f'instrument_connector: {instrument_connector}')
    print(30 * '=')
