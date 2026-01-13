from settings_manager import settings_manager
from config import Settings
import threading
import time

def test_singleton():
    print("Testing Singleton...")
    s1 = settings_manager.get_settings()
    s2 = settings_manager.get_settings()
    
    if s1 is s2:
        print("✅ Singleton works: Both instances are the same object.")
    else:
        print("❌ Singleton FAILED: Instances are different.")

def test_environment_switch():
    print("\nTesting Environment Switch...")
    settings = settings_manager.get_settings()
    initial_env = settings.environment
    print(f"Initial Environment: {initial_env}")
    
    # Change to PRE
    print("Switching to PRE...")
    settings_manager.set_environment("PRE")
    
    if settings.environment == "PRE":
        print(f"✅ Environment switched to: {settings.environment}")
    else:
        print(f"❌ Environment switch FAILED. Expected PRE, got {settings.environment}")

    # Verify internal config update (e.g., timeouts might change if logic depends on env)
    # In this app, timeouts are loaded from env vars, but set_environment might update them if implemented.
    # Let's check if the display name updates
    print(f"Display Name: {settings.environment_display_name}")

def test_thread_safety():
    print("\nTesting Thread Safety...")
    results = []
    
    def get_instance_id():
        s = settings_manager.get_settings()
        results.append(id(s))
        
    threads = [threading.Thread(target=get_instance_id) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
        
    if len(set(results)) == 1:
        print("✅ Thread Safety: All threads got the same instance.")
    else:
        print(f"❌ Thread Safety FAILED: Got {len(set(results))} different instances.")

if __name__ == "__main__":
    test_singleton()
    test_thread_safety()
    test_environment_switch()
