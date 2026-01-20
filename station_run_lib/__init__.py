"""Station run library module."""
from typing import Union
from cte_test.common.communication import adb


adb_manager: Union[adb.AdbManager, None] = None
