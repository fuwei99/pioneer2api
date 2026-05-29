import os
import json

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")

# Automatically load environment variables from local .env if it exists
env_path = os.path.join(os.path.dirname(__file__), ".env")
if os.path.exists(env_path):
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip()
                # Remove enclosing single/double quotes if present
                if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
                    v = v[1:-1]
                if k and k not in os.environ:
                    os.environ[k] = v
        print("[Env Loader] Successfully loaded environment variables from local .env file.")
    except Exception as e:
        print(f"[Env Loader] Warning: Failed to parse .env file: {e}")

def initialize_config():
    # 1. First priority: check if config.json exists and is valid
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                json.load(f)
            print("[Env Loader] Found and verified existing config.json.")
            return
        except Exception as e:
            print(f"[Env Loader] Warning: Existing config.json is invalid JSON: {e}")
            # If invalid, we can fall back to environment variable

    # 2. Second priority: copy from CONFIG environment variable
    config_env = os.environ.get("CONFIG")
    if config_env:
        try:
            # Parse to ensure it is valid JSON
            parsed_config = json.loads(config_env)
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(parsed_config, f, indent=4, ensure_ascii=False)
            print("[Env Loader] Created config.json from CONFIG environment variable.")
            return
        except Exception as e:
            raise RuntimeError(f"[Env Loader] Failed to parse or save CONFIG environment variable: {e}")

    # 3. If neither exists, raise error
    raise FileNotFoundError(
        "[Env Loader] Configuration not found. Please provide config.json or set the CONFIG environment variable."
    )

# Automatically run the check on module import
initialize_config()
