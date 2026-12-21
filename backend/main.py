"""
Canonical backend entrypoint re-exporting FastAPI `app` from `app.main`.

Supports both `uvicorn app.main:app` (Render/Docker) and `uvicorn main:app` (local/legacy).
"""

import os
import sys
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from app.main import (  # noqa: E402, F401
    EEConfigRequest,
    EvidenceItem,
    EvidenceSubmission,
    app,
    ee_state,
    evaluate_image_blur,
    evidence_db,
)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=False,
    )
