# Lab 1: the slow legacy system and the profile store

0. Unzip this folder somewhere in your user folder (Desktop or Documents), not in a temporary or cloud-synced folder.
1. Install [Docker Desktop](https://docs.docker.com/get-started/get-docker/) (start it) and [Python 3](https://www.python.org/downloads/) (3.10 or newer).
2. Open a terminal in this folder, then create a venv and start Jupyter:
   - Mac, Linux: `python3 -m venv .venv` then `.venv/bin/pip install jupyterlab` then `.venv/bin/jupyter lab`
   - Windows: `py -m venv .venv` then `.venv\Scripts\pip install jupyterlab` then `.venv\Scripts\jupyter lab`
3. In Jupyter, open `s0_setup.ipynb` and run it (it installs the rest and starts the lab), then open `s1_lab.ipynb`.
4. When you are done: run the last cell of `s0_setup.ipynb` (stop), or `docker compose down` in this folder.
