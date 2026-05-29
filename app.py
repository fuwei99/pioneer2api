import os
import json
import threading
import env_loader
from fastapi import FastAPI, Request, Response
from fastapi.responses import StreamingResponse
import httpx
import uvicorn

# Global state for configuration and key rotation
_config_lock = threading.Lock()
_last_config_mtime = 0
_pioneer_keys = []
_api_key_auth = None
_target_url = "https://api.pioneer.ai"
_key_index = 0

config_path = os.path.join(os.path.dirname(__file__), "config.json")

def load_config():
    global _last_config_mtime, _pioneer_keys, _target_url, _api_key_auth
    try:
        if not os.path.exists(config_path):
            return
        mtime = os.path.getmtime(config_path)
        if mtime != _last_config_mtime:
            with open(config_path, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if not content:
                    return  # Skip empty files (e.g. during concurrent writes)
                config = json.loads(content)
            
            new_keys = config.get("pioneer_keys", [])
            new_target = config.get("target_url", "https://api.pioneer.ai").rstrip("/")
            new_auth = config.get("api_key", None)
            
            with _config_lock:
                _pioneer_keys = new_keys
                _target_url = new_target
                _api_key_auth = new_auth
                _last_config_mtime = mtime
            print(f"[Config] Reloaded configuration. Pioneer Keys: {len(new_keys)}, Target: {new_target}, Auth Key Configured: {new_auth is not None}")
    except json.JSONDecodeError:
        # Keep old config if file is temporarily invalid JSON (e.g. during manual saving)
        pass
    except Exception as e:
        print(f"[Config] Error loading config: {e}")

# Perform initial configuration load
load_config()

def get_auth_key_and_target():
    global _target_url, _api_key_auth
    load_config()  # Dynamic reload check
    
    with _config_lock:
        return _api_key_auth, _target_url

def get_next_pioneer_key():
    global _key_index, _pioneer_keys
    with _config_lock:
        if not _pioneer_keys:
            return None
        key = _pioneer_keys[_key_index % len(_pioneer_keys)]
        _key_index = (_key_index + 1) % len(_pioneer_keys)
        return key

app = FastAPI(title="Pioneer API Key Rotator & Passthrough")

# Reuse a single httpx AsyncClient with a generous timeout for large model responses
client = httpx.AsyncClient(timeout=600.0)

@app.on_event("shutdown")
async def shutdown_event():
    await client.aclose()

@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"])
async def proxy_passthrough(request: Request, path: str):
    # Fetch proxy auth key and target url
    auth_key, target = get_auth_key_and_target()
    
    # Check client authorization if configured
    if auth_key:
        client_auth = request.headers.get("authorization", "")
        expected_bearer = f"Bearer {auth_key}"
        if client_auth != expected_bearer and client_auth != auth_key:
            return Response(
                content=json.dumps({"detail": "Invalid proxy API key (unauthorized)"}),
                status_code=401,
                media_type="application/json"
            )

    # Fetch rotated Pioneer key ONLY after authorization check passes
    pioneer_key = get_next_pioneer_key()

    # Construct target URL
    url = f"{target}/{path}"
    if request.url.query:
        url += f"?{request.url.query}"
    
    # Prepare headers
    headers = dict(request.headers)
    
    # Remove hop-by-hop or auto-generated headers that we want httpx to recalculate
    headers.pop("host", None)
    headers.pop("content-length", None)
    
    # Inject selected Pioneer API key
    if pioneer_key:
        headers["authorization"] = f"Bearer {pioneer_key}"
        masked_key = f"{pioneer_key[:10]}...{pioneer_key[-10:]}" if len(pioneer_key) > 20 else "***"
        print(f"[Proxy] Routing request to {url} using rotated key: {masked_key}")
    else:
        headers.pop("authorization", None)
        print(f"[Proxy] Routing request to {url} (No Pioneer keys configured)")

    # Read client request body
    body = await request.body()
    
    # Send the request to target API
    req = client.build_request(
        method=request.method,
        url=url,
        headers=headers,
        content=body
    )
    
    try:
        r = await client.send(req, stream=True)
    except Exception as e:
        print(f"[Proxy Error] Failed to connect to downstream target: {e}")
        return Response(content=f"Proxy connection error: {str(e)}", status_code=502)

    # Clean response headers
    resp_headers = dict(r.headers)
    # Remove encoding/transfer headers since StreamingResponse handles chunked transfers
    resp_headers.pop("content-encoding", None)
    resp_headers.pop("transfer-encoding", None)
    resp_headers.pop("content-length", None)
    
    # Define generator to stream content back
    async def generate_response():
        try:
            async for chunk in r.aiter_bytes():
                yield chunk
        finally:
            await r.aclose()
            
    return StreamingResponse(
        generate_response(),
        status_code=r.status_code,
        headers=resp_headers,
        media_type=r.headers.get("content-type")
    )

if __name__ == "__main__":
    # Load initial host/port configuration (or use defaults)
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
    except Exception:
        config = {}
        
    host = config.get("host", "127.0.0.1")
    port = config.get("port", 8000)
    
    # Allow overrides via standard environment variables (critical for cloud/Hugging Face)
    host = os.environ.get("HOST", host)
    port = int(os.environ.get("PORT", port))
    
    print(f"Starting Pioneer API Key Rotator proxy at http://{host}:{port}")
    print(f"Targeting: {config.get('target_url', 'https://api.pioneer.ai')}")
    uvicorn.run(app, host=host, port=port)
