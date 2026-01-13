
try:
    from PyInstaller.utils.hooks import copy_metadata, collect_data_files
    print("Checking metadata for streamlit...")
    meta = copy_metadata('streamlit')
    print(f"Found {len(meta)} metadata files.")
    for src, dest in meta:
        print(f"  Src: {src}")
        print(f"  Dest: {dest}")

    print("\nChecking data files for streamlit...")
    data = collect_data_files('streamlit')
    print(f"Found {len(data)} data files.")
except ImportError:
    print("PyInstaller not installed or accessible.")
except Exception as e:
    print(f"Error: {e}")
