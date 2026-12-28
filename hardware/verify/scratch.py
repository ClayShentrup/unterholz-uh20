"""scratch.folder(prefix): a temporary folder that goes when the program ends, a failure included. KEEP_TMP=1 keeps it and says where. A raw run is up to 2 GB: left behind, they fill the disk.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import atexit, os, shutil, sys, tempfile


def folder(prefix="uh20_", dir=None):
    d = tempfile.mkdtemp(prefix=prefix, dir=dir); pid = os.getpid()
    if os.environ.get("KEEP_TMP"): print("kept:", d, file=sys.stderr)
    else: atexit.register(lambda: os.getpid() == pid and shutil.rmtree(d, ignore_errors=True))   # a forked worker leaves its parent's folder alone
    return d
