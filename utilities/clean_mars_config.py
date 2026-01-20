import os
from mars.context import station


def clean_mars_config_files():
  """
  Check project_id from station parameter
  Check all the files under mars_preference
  If not include project_id, then remove
  """
  project_id = station.identity.project_id
  user_folder = os.path.expanduser('~')
  mars_preference = os.path.join(user_folder, '.mars_preference')

  if not os.path.exists(mars_preference):
    return

  filenames = os.listdir(mars_preference)
  for filename in filenames:
    file = os.path.join(mars_preference, filename)
    if not os.path.exists(file):
      continue
    if project_id in filename:
      continue
    try:
      os.remove(file)
    except Exception as e:
      print(e)
