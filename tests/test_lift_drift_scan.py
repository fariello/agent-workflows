from __future__ import annotations

import unittest


class LiftDriftScanGuardTests(unittest.TestCase):
    """Retired under IPD 46woz-kip83 (source-guard cleanup).

    The AST drift scans pinning runner_shared.py source were deleted in favor of
    behavioral tests in tests/test_liftaudit_stop_halts_run.py and type checking.
    """

    pass


if __name__ == "__main__":
    unittest.main()
