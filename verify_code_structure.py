
import ast
import sys
from pathlib import Path

file_path = Path('views/execution_view.py')

with open(file_path, 'r', encoding='utf-8') as f:
    tree = ast.parse(f.read())

checkbox_found = False
call_arg_found = False

class Visitor(ast.NodeVisitor):
    def visit_Call(self, node):
        global checkbox_found, call_arg_found
        
        # Check for st.checkbox call with specific text
        if isinstance(node.func, ast.Attribute) and node.func.attr == 'checkbox':
            if node.args and isinstance(node.args[0], ast.Constant):
                if "Activar mode cobertura de nodes" in node.args[0].value:
                    print(f"FOUND: Checkbox 'Activar mode cobertura de nodes'")
                    checkbox_found = True
        
        # Check for run_login_tests call with node_coverage_mode arg
        if isinstance(node.func, ast.Name) and node.func.id == 'run_login_tests':
             for keyword in node.keywords:
                 if keyword.arg == 'node_coverage_mode':
                     print(f"FOUND: run_login_tests called with node_coverage_mode={keyword.value}")
                     call_arg_found = True
        
        self.generic_visit(node)

Visitor().visit(tree)

if checkbox_found and call_arg_found:
    print("VERIFICATION SUCCESSFUL: Code modifications detected.")
    sys.exit(0)
else:
    print("VERIFICATION FAILED: Missing modifications.")
    if not checkbox_found: print("- Checkbox not found")
    if not call_arg_found: print("- Argument not passed")
    sys.exit(1)
