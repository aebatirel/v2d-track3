import importlib.util, os
def oracle(name):
    path = os.path.join('/home/user/v2d-track3/sealed/m4_tasks', f'oracle_{name}.py')
    spec = importlib.util.spec_from_file_location(f'oracle_{name}_neg', path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
