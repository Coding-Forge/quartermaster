"""Install external-only test doubles, then let the exact production CMD run."""

import atexit
import os
import sys


if "ONTOLOGY_TEST_STARTUP_FIXTURE" in os.environ:
    try:
        sys.path.insert(0, "/app/ontology")
        sys.path.append("/test-contracts/managed")
        from test_managed_supported_startup_support import install_external_boundaries

        _boundaries = install_external_boundaries(os.environ["ONTOLOGY_TEST_STARTUP_FIXTURE"])
        atexit.register(_boundaries.close)
    except BaseException:
        # Python normally reports and ignores sitecustomize failures. Never
        # fall through into a real SDK/network path if the guard installation
        # failed. This is setup failure, NOT the DNS-exit regression's path.
        os.write(2, b"test-external-fixture-installation-failed\n")
        os._exit(79)
