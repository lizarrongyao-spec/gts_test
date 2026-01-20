"""
Mars configuration callback collection for dragonfly.
"""
import mars_config_callback.callback as mars_callback


init = None
auto_start = None
test_start = None
teardown = None
cleanup = None
destroy = None


def load():
  global init, test_start, teardown, cleanup, destroy, auto_start
  init = mars_callback.init
  auto_start = mars_callback.auto_start
  test_start = mars_callback.setup
  teardown = mars_callback.teardown
  cleanup = mars_callback.cleanup
  destroy = mars_callback.destroy
