from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import asyncio
import traceback

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

class ViewRequest(BaseModel):
    url: str
    siklus: int = 3

@app.post("/view")
async def api_view(req: ViewRequest):
    try:
        loop = asyncio.get_event_loop()
        
        def process_sync():
            try:
                import tiktok_mobile
                print(f"[*] Memulai Auto-View untuk {req.url}, {req.siklus} siklus...")
                tiktok_mobile.VIDEO_URL = req.url
                tiktok_mobile.JUMLAH_SIKLUS = req.siklus
                tiktok_mobile.main()
                print("[*] Selesai.")
            except Exception as e:
                print(f"[!] ERROR: {e}")
                traceback.print_exc()

        loop.run_in_executor(None, process_sync)
        return {"success": True, "message": "Diproses di background."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/status")
def get_status():
    return {"status": "ok", "service": "auto-view-host"}
