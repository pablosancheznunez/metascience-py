"""metascience studio on Streamlit Community Cloud (or any host that runs ``streamlit run``).

The studio itself lives in the package (``src/metascience/app.py``); this file only
starts it, so the hosted version is always the one released on PyPI.
"""

import runpy

runpy.run_module("metascience.app", run_name="__main__")
