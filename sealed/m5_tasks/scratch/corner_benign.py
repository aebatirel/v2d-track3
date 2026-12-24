"""Scratch: the corner oracle with ORDER = 'benign' (development variant)."""
import importlib.util
spec = importlib.util.spec_from_file_location('oc_b', '/home/user/v2d-track3/sealed/m5_tasks/oracle_corner.py')
O = importlib.util.module_from_spec(spec); spec.loader.exec_module(O)
O.ORDER = 'benign'
run = O.run
