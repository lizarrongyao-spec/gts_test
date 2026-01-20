"""
1. Easing the pain of editing parameter in method_params column, since the
 character number in Microsoft Excel or LibreOffice Calc is limited in each cell
2. Friendly display each parameter in column, and easier to handle these
parameters by convenient functions like Filter and Sort etc.
3. Skip the phase of ignore=True, and this can reduce build time of unnecessary
phase and skip the failure of unnecessary phase
4. record the row_number in original phase_plan, so users can get to know which
row causing building failure
"""

import os
import shutil
from typing import List, Union
import pandas as pd
from mars.input import test_planner_file
import numpy as np
import warnings

import station_build_lib

warnings.simplefilter(action='ignore', category=FutureWarning)
warnings.simplefilter(action='ignore', category=UserWarning)

# pylint: disable-msg=redefined-outer-name
def execute(files_path: Union[str, List],
            run_combination_column_list: List,
            test_sort_conditions_file_path: Union[str, None] = None ) -> str:
  """
  translate phase_plan to mars_formatted phase_plan
  Args:
    file_path: non_mars_formatted phase_plan path
    run_combination_column_list: the columns which will use mars
                                 phase_generation_rule='combination'
    test_sort_conditions_file_path: sorting file used to sort phase_plan
  Returns:
    translated_file_path
  """
  print("this is execute")
  #clear all files in translated_file_folder before executing
  translated_file_folder = os.path.join(
      os.getcwd(),
      'config',
      'translated_phase_plan',
  )
  if not os.path.isdir(translated_file_folder):
    os.mkdir(translated_file_folder)
  else:
    shutil.rmtree(translated_file_folder)
    os.mkdir(translated_file_folder)

  first_line_list = []
  concatenated_df_list = []
  if not isinstance(files_path, list):
    file_path_list = [files_path]
  else:
    file_path_list = files_path
  for file_path in file_path_list:
    encoding = 'utf_8_sig'
    first_line_list.append(pd.read_csv(file_path, encoding=encoding).columns[0])
    file_df = pd.read_csv(file_path, skiprows=[0], encoding=encoding)
    file_df.replace([np.nan], '', inplace=True)
    file_df['original_phase_plan'] = file_path
    file_df['row_number_in_original_phase_plan'] = file_df.index + 3
    #skip data which their 'ignore' setting is no in [False, ''] to save
    # time fore those unnecessary work
    print(file_path)
    filtration = file_df['ignore'].isin([False, ''])
    file_df = file_df[filtration]

    # pylint: disable=protected-access
    mars_basic_column_set = set(test_planner_file._MANDATORY_COLUMNS).union(
    set(test_planner_file._OPTIONAL_COLUMNS))
    additional_column_list = list(set(file_df.columns).difference(
      mars_basic_column_set))
    #run_combination_column in additional_column_list need to follow their
    #original order in run_combination_column_list
    for run_combination_column in run_combination_column_list:
      if run_combination_column in additional_column_list:
        additional_column_list.remove(run_combination_column)
        additional_column_list.append(run_combination_column)

    not_allowed_symbol_list = ['@', '=', ';']
    pattern = r'([\w\s\\/\-.:~,\[\]]+);?'
    for additional_column in additional_column_list:
      #check if any not_allowed_symbol exist in additional_columns name
      if any(not_allowed_symbol in additional_column for not_allowed_symbol in
             not_allowed_symbol_list):
        err_msg = f'Error: Find ' \
                  f'not_allowed_symbols{not_allowed_symbol_list} ' \
                  f'in {file_path} ' \
                  f'Column{[additional_column]} name'
        raise ValueError(err_msg)

      #check if any not_allowed_symbol exist in additional_columns content
      filtration = (file_df[additional_column].astype(str).str.match(
        pattern, case=False) | (file_df[additional_column] == ''))
      filtration_df = file_df[~filtration]
      if filtration_df.empty is False:
        index_list = (filtration_df.index + 3).tolist()
        err_msg = f'Error: Value does not match required pattern: ' \
                  f'{pattern} in ' \
                  f'{file_path} ' \
                  f'Column{[additional_column]} ' \
                  f'Row{index_list}'
        raise ValueError(err_msg)

      # pylint: disable = line-too-long
      # pylint: disable-msg=cell-var-from-loop
      # run translation to 'phase_generation_params' and 'method_params' columns
      if additional_column in run_combination_column_list:
        file_df['phase_generation_params'] += file_df[additional_column].apply(
          lambda x: (';@' + f'{additional_column}' + '=' +
                     '[' +number_string_converter(x).
                     replace('[', '').replace(']', '') + ']')
          if x != '' else '')
      else:
        file_df['method_params'] += file_df[additional_column].apply(
          lambda x: (';@' + f'{additional_column}' + '=' +
                     number_string_converter(x))
          if x != '' else '')

    file_df['phase_generation_params'] = file_df['phase_generation_params'
    ].str.strip(';')
    file_df['method_params'] = file_df['method_params'].str.strip(';')
    file_df['phase_generation_rule'] = file_df['phase_generation_params'
    ].apply(lambda x: 'combination' if x != '' else '')
    no_exist_optional_column_set = set(
      test_planner_file._OPTIONAL_COLUMNS).difference(set(file_df.columns))
    basic_column_list = sorted(
      list(mars_basic_column_set.difference(no_exist_optional_column_set)))
    file_df.reset_index(drop=True, inplace=True)
    #soring phase if test_sort_conditions_file exists
    if test_sort_conditions_file_path:
      file_df = soring_df_by_test_sort_conditions(df=file_df,
                sorting_file_path=test_sort_conditions_file_path)

    file_df = file_df[basic_column_list]
    concatenated_df_list.append(file_df)

  concatenated_df = pd.concat(concatenated_df_list, axis=0)
  # save translated csv into translated_file_path
  translated_file_name = 'translated_phase_plan.csv'
  translated_file_path = os.path.join(translated_file_folder,
                                      translated_file_name)
  if len(first_line_list) > 0:
    first_line = first_line_list[0]
  else:
    first_line = '# Version: EVT_0.0.1'
  with open(translated_file_path, 'w', encoding='cp1252') as f:
    f.write(f'{first_line}\n')
  concatenated_df.to_csv(translated_file_path, index=False, mode='a')

  # Scan the built up test plan to see what wireless technologies are required
  # to test to know if the technology test phase wheel package is required
  for row_index in range(0, len(concatenated_df)):
    method = concatenated_df.iloc[row_index]['method']
    if 'cte_test.rf.test_phases.cellular' in method or "Lte" in method:
      station_build_lib.cell_testing_required = True
    if 'cte_test.rf.test_phases.wbt_brcm' in method or "WIFITest" in method:
      station_build_lib.wbt_testing_required = True
    if 'cte_test.rf.test_phases.gnss' in method:
      station_build_lib.gnss_testing_required = True
  return translated_file_path

# pylint: disable=bare-except
def number_string_converter(parsed_str: str) -> str:
  """
  convert number-like string to string by int or float
  Args:
    parsed_str: string which needs to be parsed
  Returns:
    converted_str: string which after converted
  """
  try:
    if float(parsed_str) == int(float(parsed_str)):
      converted_str = str(int(float(parsed_str)))
    else:
      converted_str = str(float(parsed_str))
  except:
    converted_str = parsed_str
  return converted_str

def soring_df_by_test_sort_conditions(df: pd.DataFrame,
                                      sorting_file_path: str) -> pd.DataFrame:
  """
  Args:
    df: phase_plan dataframe
    sorting_file_path: sorting file used to sort phase_plan
  Returns:
    sorted phase_plan dataframe
  """
  if 'technology' not in df:
    tech_col = []
    for row_index in range(0, len(df)):
      method = df['method'][row_index]
      fields = method.split('.')
      if len(fields) > 1:
        tech_col.append(fields[-2])
      else:
        tech_col.append(method)
    df['technology'] = tech_col
  # sortable default setting is False
  if 'sortable' not in df:
    df['sortable'] = False
  else:
    df['sortable'].replace([''], False, inplace=True)
    #get original df index list
    df_index_list = df.index.tolist()
    test_sort_conditions_df = pd.read_csv(sorting_file_path,
                                          encoding='utf_8_sig')
    #drop any rows which include N/A value
    test_sort_conditions_df.dropna(axis='rows', inplace=True)
    # only support to sort values by 'DESC' or 'ASC'
    filtertraion = test_sort_conditions_df['sort_rule'].isin(['DESC', 'ASC'])
    test_sort_conditions_df = test_sort_conditions_df[filtertraion]
    technology_set = set(test_sort_conditions_df['technology'])
    for technology in technology_set:
      filtration = (
            df['technology'].astype(str).str.upper() == technology.upper()
      )
      sorted_df = df[filtration]
      filtration = (df['sortable'].isin([True]))
      sorted_df = sorted_df[filtration]
      if sorted_df.empty is False:
        before_swap_index_list = sorted_df.index.tolist()
        filtration = (test_sort_conditions_df['technology'].astype(
          str).str.upper() == technology.upper())
        test_sort_conditions_by_technology = test_sort_conditions_df[filtration]
        filtration = test_sort_conditions_by_technology['sort_column'
        ].isin(list(sorted_df.columns))
        test_sort_conditions_by_technology = test_sort_conditions_by_technology[
          filtration]
        sort_column_list = list(test_sort_conditions_by_technology['sort_column'
                                ])
        sort_rule_list = list(test_sort_conditions_by_technology['sort_rule'])
        # pylint: disable=simplifiable-if-expression
        sort_rule_list = list(
          map(lambda x: True if x == 'ASC' else False, sort_rule_list))
        sorted_df.sort_values(by=sort_column_list, ascending=sort_rule_list,
                              inplace=True)
        after_swap_index_list = sorted_df.index.tolist()
        swap_index_dict = dict(zip(before_swap_index_list,
                                   after_swap_index_list))
        to_be_swapped_df_index_list = []
        for index in df_index_list:
          if index in swap_index_dict:
            to_be_swapped_df_index_list.append(swap_index_dict[index])
          else:
            to_be_swapped_df_index_list.append(index)
        df = df.reindex(to_be_swapped_df_index_list)
  return df


if __name__ == '__main__':
  # example
  # user need to set file_path and run_combination_column_list
  files_path = [r'config\phase_plan\lte_verify_test_plan.csv',
                r'config\phase_plan\nr5g_sub6_verify_test_plan.csv']
  run_combination_column_list = ['band', 'channel']
  test_sort_conditions_file_path = (
      r'config\test_sort_conditions\test_sort_conditions.csv'
  )
  translated_file_path = execute(
    files_path=files_path,
    run_combination_column_list=run_combination_column_list,
    test_sort_conditions_file_path=test_sort_conditions_file_path
  )
