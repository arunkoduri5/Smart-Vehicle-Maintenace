"""Start the app and open its local UI after the server becomes ready."""
import threading
import time
import urllib.request
import webbrowser
import uvicorn


def open_when_ready():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(100):
        try:
            with opener.open('http://127.0.0.1:8000/health',timeout=0.5) as response:
                if response.status == 200:
                    webbrowser.open('http://127.0.0.1:8000')
                    return
        except Exception:
            time.sleep(0.1)


if __name__ == '__main__':
    from seed_demo import ensure_demo
    ensure_demo()
    threading.Thread(target=open_when_ready,daemon=True).start()
    uvicorn.run('app.main:app',host='127.0.0.1',port=8000)
