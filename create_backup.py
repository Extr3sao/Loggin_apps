import zipfile
import os
import datetime

def create_backup():
    # Setup backup directory
    source_dir = os.getcwd()
    backup_parent_dir = os.path.join(source_dir, "backups")
    if not os.path.exists(backup_parent_dir):
        os.makedirs(backup_parent_dir)

    # Generate filename with timestamp
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_filename = f"backup_{timestamp}.zip"
    backup_path = os.path.join(backup_parent_dir, backup_filename)
    
    # Define exclusions
    exclusions = {
        '.venv', 
        '__pycache__', 
        '.pytest_cache', 
        '.mypy_cache', 
        '.git', 
        'backups', 
        '.vscode', 
        '.idea',
        'node_modules'
    }
    
    print(f"Starting backup of '{source_dir}' to '{backup_path}'...")
    
    file_count = 0
    try:
        with zipfile.ZipFile(backup_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(source_dir):
                # Modify dirs in-place to skip excluded directories
                dirs[:] = [d for d in dirs if d not in exclusions]
                
                for file in files:
                    if file.endswith('.pyc') or file == backup_filename:
                        continue
                    
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, source_dir)
                    
                    try:
                        zipf.write(file_path, arcname)
                        file_count += 1
                    except PermissionError:
                        print(f"Warning: Permission denied accessing {file_path}, skipping.")
                    except OSError as e:
                        print(f"Warning: Could not archive {file_path}: {e}")

        print(f"Backup created successfully!")
        print(f"Archive: {backup_path}")
        print(f"Files archived: {file_count}")
        
    except Exception as e:
        print(f"CRITICAL ERROR: Failed to create backup: {e}")

if __name__ == "__main__":
    create_backup()
