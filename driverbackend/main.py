from __future__ import annotations
import os, threading, time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
import cv2, mediapipe as mp, numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision
from scipy.spatial import distance as dist

ROOT = Path(__file__).resolve().parent
MODEL_PATH = Path(os.getenv('MODEL_PATH', ROOT / 'model' / 'best_drowsiness_model.h5'))
if not MODEL_PATH.exists(): MODEL_PATH = ROOT / 'best_drowsiness_model.h5'
LANDMARKER_PATH = Path(os.getenv('FACE_LANDMARKER_PATH', ROOT / 'face_landmarker.task'))
CAUTION_THRESHOLD = float(os.getenv('CAUTION_THRESHOLD', '0.40'))
DROWSY_THRESHOLD = float(os.getenv('DROWSY_THRESHOLD', '0.70'))
DROWSY_EXIT_THRESHOLD = float(os.getenv('DROWSY_EXIT_THRESHOLD', '0.55'))
SMOOTHING_WINDOW = int(os.getenv('SMOOTHING_WINDOW', '7'))
DROWSY_PERSISTENCE = int(os.getenv('DROWSY_PERSISTENCE', '3'))
EAR_THRESHOLD = float(os.getenv('EAR_THRESHOLD', '0.22'))
LONG_CLOSURE_SECONDS = float(os.getenv('LONG_CLOSURE_SECONDS', '1.5'))
MAX_FRAME_BYTES = 3 * 1024 * 1024
LEFT_EYE, RIGHT_EYE = [362,385,387,263,373,380], [33,160,158,133,153,144]
model: Any | None = None
model_error: str | None = None
landmarker: Any | None = None
model_lock = threading.Lock()

class Session:
    def reset(self):
        self.probabilities = deque(maxlen=SMOOTHING_WINDOW); self.blinks = 0
        self.closed_since = None; self.drowsy_cycles = 0; self.state = 'ALERT'
session = Session(); session.reset()

def ear(landmarks, indexes, width, height):
    points = [np.array([landmarks[i].x * width, landmarks[i].y * height]) for i in indexes]
    p1,p2,p3,p4,p5,p6 = points
    return float((dist.euclidean(p2,p6)+dist.euclidean(p3,p5))/(2*dist.euclidean(p1,p4)))

def load_services():
    global model, model_error, landmarker
    if LANDMARKER_PATH.exists():
        opts = mp_vision.FaceLandmarkerOptions(base_options=mp_python.BaseOptions(model_asset_path=str(LANDMARKER_PATH)), running_mode=mp_vision.RunningMode.IMAGE, num_faces=2, min_face_detection_confidence=.5, min_face_presence_confidence=.5, min_tracking_confidence=.5)
        landmarker = mp_vision.FaceLandmarker.create_from_options(opts)
    else: model_error = 'MediaPipe face_landmarker.task is missing.'
    if not MODEL_PATH.exists():
        model_error = f'Trained model is missing. Place best_drowsiness_model.h5 at {ROOT / "model"}.'; return
    try:
        from tensorflow.keras.models import load_model
        model = load_model(MODEL_PATH, compile=False)
    except Exception as exc:
        model_error = f'Could not load the trained model: {type(exc).__name__}. Check TensorFlow/Keras compatibility.'

def decide(smoothed, closure):
    if session.state == 'DROWSY' and smoothed >= DROWSY_EXIT_THRESHOLD: return 'DROWSY'
    session.drowsy_cycles = session.drowsy_cycles + 1 if smoothed >= DROWSY_THRESHOLD else 0
    if session.drowsy_cycles >= DROWSY_PERSISTENCE or closure >= LONG_CLOSURE_SECONDS: return 'DROWSY'
    return 'CAUTION' if smoothed >= CAUTION_THRESHOLD or closure > 0 else 'ALERT'

def copy_for(state):
    return {'ALERT':('Driver appears alert','Continue driving normally'),'CAUTION':('Fatigue indicators need attention','Stay attentive and consider a short break'),'DROWSY':('Drowsiness detected','Take a break and pull over safely')}[state]

@asynccontextmanager
async def lifespan(app):
    load_services(); yield
    if landmarker: landmarker.close()
app = FastAPI(title='DrowseGuard API', version='3.0.0', lifespan=lifespan)
origins = [x.strip() for x in os.getenv('CORS_ORIGINS','http://localhost:5173,http://127.0.0.1:5173').split(',') if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=['GET','POST'], allow_headers=['Content-Type'])

@app.middleware('http')
async def support_api_prefix(request: Request, call_next):
    # In the Docker Space, the React build calls same-origin /api/* endpoints.
    if request.scope['path'].startswith('/api/'):
        request.scope['path'] = request.scope['path'][4:] or '/'
    return await call_next(request)

@app.get('/health')
def health(): return {'status':'ok','model':'loaded' if model else 'not_loaded','mediapipe':'ready' if landmarker else 'not_ready','detail':model_error}
@app.get('/model-info')
def model_info(): return {'name':'MobileNetV2','input_shape':[224,224,3],'classification':'binary sigmoid','class_mapping':{'Drowsy':0,'Non Drowsy':1},'status':'loaded' if model else 'not_loaded','detail':model_error}
@app.post('/session/reset')
def reset(): session.reset(); return {'message':'Session reset successfully'}

@app.post('/predict')
async def predict(request: Request):
    started = time.perf_counter(); raw = await request.body()
    if not raw or len(raw) > MAX_FRAME_BYTES: raise HTTPException(400, 'Provide a JPEG frame smaller than 3 MB.')
    frame = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if frame is None: raise HTTPException(400, 'Frame could not be decoded as an image.')
    if model is None: raise HTTPException(503, model_error or 'Trained model is unavailable.')
    if landmarker is None: raise HTTPException(503, 'MediaPipe face landmarker is unavailable.')
    h,w = frame.shape[:2]; rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    faces = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)).face_landmarks
    elapsed = round((time.perf_counter()-started)*1000,1)
    if not faces:
        session.closed_since = None
        return {'success':True,'state':'NO_FACE','face_count':0,'message':'Position your face inside the camera frame.','recommendation':'Keep one driver in frame.','processing_ms':elapsed,'model':'MobileNetV2'}
    if len(faces)>1:
        session.closed_since = None
        return {'success':True,'state':'MULTIPLE_FACES','face_count':len(faces),'message':'Multiple faces detected','recommendation':'Keep one driver in frame.','processing_ms':elapsed,'model':'MobileNetV2'}
    left,right = ear(faces[0],LEFT_EYE,w,h),ear(faces[0],RIGHT_EYE,w,h); average=(left+right)/2; now=time.monotonic()
    if average < EAR_THRESHOLD: session.closed_since = session.closed_since or now
    else:
        if session.closed_since and now-session.closed_since < .4: session.blinks += 1
        session.closed_since = None
    closure = now-session.closed_since if session.closed_since else 0.0
    # Authoritative mapping: sigmoid output is P(Non Drowsy=1), hence P(Drowsy)=1-output.
    batch = np.expand_dims(cv2.resize(rgb,(224,224)).astype(np.float32)/255.0, axis=0)
    with model_lock: non_drowsy = float(model.predict(batch, verbose=0)[0][0])
    drowsy = float(np.clip(1-non_drowsy,0,1)); session.probabilities.append(drowsy); smooth=float(np.mean(session.probabilities))
    state=decide(smooth,closure); session.state=state; message,recommendation=copy_for(state)
    return {'success':True,'state':state,'face_count':1,'drowsy_probability':round(smooth,4),'alert_probability':round(1-smooth,4),'raw_drowsy_probability':round(drowsy,4),'confidence':round(max(smooth,1-smooth),4),'message':message,'recommendation':recommendation,'processing_ms':round((time.perf_counter()-started)*1000,1),'model':'MobileNetV2','ear':{'left':round(left,4),'right':round(right,4),'average':round(average,4),'eyes_closed_for':round(closure,2),'blink_count':session.blinks}}

STATIC_DIR = Path(os.getenv('STATIC_DIR', ROOT / 'static'))
if STATIC_DIR.is_dir():
    app.mount('/', StaticFiles(directory=str(STATIC_DIR), html=True), name='frontend')

