"""Select the disposable library before any test module can import backend.core."""

import os
import tempfile

_library = tempfile.TemporaryDirectory(prefix="kewat-unit-")
os.environ["KEWAT_DATA"] = _library.name
os.environ["KEWAT_BACKUPS"] = os.path.join(_library.name, "backups")
