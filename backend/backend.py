from fastapi import FastAPI, Depends, HTTPException, Form, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from motor.motor_asyncio import AsyncIOMotorClient
from passlib.context import CryptContext
from jose import jwt
from bson import ObjectId
from datetime import datetime, timedelta
import os
import cv2
import threading
import time
import json

# ---------------- AUTH ----------------
SECRET_KEY = "supersecretkey"
ALGORITHM = "HS256"

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


def hash_password(p: str) -> str:
    return pwd_context.hash(p)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(data: dict):
    expire = datetime.utcnow() + timedelta(minutes=60)
    data.update({"exp": expire})
    return jwt.encode(data, SECRET_KEY, algorithm=ALGORITHM)


async def get_current_user(token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str | None = payload.get("sub")
        if not username:
            raise HTTPException(status_code=401, detail="Invalid token")

        user = await user_collection.find_one({"username": username})
        if not user:
            raise HTTPException(status_code=401, detail="Invalid token")

        user["_id"] = str(user["_id"])
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.JWTError:
        raise HTTPException(status_code=401, detail="Token invalid")


# ---------------- FASTAPI ----------------
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://192.168.1.121:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------- STATIC IMAGE SERVING ----------------
DATA_DIR = "../data"
os.makedirs(DATA_DIR, exist_ok=True)
app.mount("/static-data", StaticFiles(directory=DATA_DIR), name="static-data")

# ---------------- MONGODB ----------------
client = AsyncIOMotorClient("mongodb://192.168.1.121:27017")
global_db = client["global_db"]
user_collection = global_db["users"]

# ---------------- STREAM READER ----------------
latest_frames = {}
last_frame_time = {}
rtsp_threads = {}


def start_rtsp_reader(key: str, rtsp_url: str):
    if key in rtsp_threads:
        return

    def loop():
        cap = None
        last_success = 0
        last_try = 0

        while True:
            now = time.time()

            if cap is None or not cap.isOpened():
                if now - last_try >= 10:
                    if cap:
                        cap.release()
                    cap = cv2.VideoCapture(rtsp_url)
                    last_try = now
                time.sleep(0.5)
                continue

            ret, frame = cap.read()
            if ret:
                latest_frames[key] = frame
                last_frame_time[key] = now
                last_success = now
            else:
                if now - last_success >= 10:
                    cap.release()
                    cap = None
                    last_try = 0
                time.sleep(0.3)

    t = threading.Thread(target=loop, daemon=True)
    t.start()
    rtsp_threads[key] = t


# ---------------- AUTH ----------------
@app.post("/signup")
async def signup(
    username: str = Form(...),
    password: str = Form(...),
    streams_json: str = Form(...),
):
    if await user_collection.find_one({"username": username}):
        raise HTTPException(400, "Username exists")

    db_name = f"user_{username}_db"
    hashed = hash_password(password)

    await user_collection.insert_one(
        {
            "username": username,
            "password": hashed,
            "db_name": db_name,
        }
    )

    user_db = client[db_name]
    streams = json.loads(streams_json)
    for i, s in enumerate(streams):
        s["order_index"] = i

    await user_db["streams"].insert_many(streams)
    return {"message": "User created"}


@app.post("/token")
async def login(form: OAuth2PasswordRequestForm = Depends()):
    u = await user_collection.find_one({"username": form.username})
    if not u or not verify_password(form.password, u["password"]):
        raise HTTPException(400, "Invalid credentials")

    return {
        "access_token": create_access_token({"sub": form.username}),
        "token_type": "bearer",
    }


# ---------------- STREAMS ----------------
@app.get("/streams")
async def get_streams(user=Depends(get_current_user)):
    user_db = client[user["db_name"]]
    streams = []
    now = time.time()

    cursor = user_db["streams"].find().sort("order_index", 1)
    async for s in cursor:
        s["_id"] = str(s["_id"])
        key = f"{user['username']}_{s['stream_id']}"
        last = last_frame_time.get(key, 0)
        s["status"] = "online" if now - last < 3 else "offline"
        streams.append(s)

        start_rtsp_reader(key, s["rtsp_url"])

    return {"streams": streams}


# ---------------- IMAGES ----------------
@app.get("/images")
async def list_images(user=Depends(get_current_user)):
    user_db = client[user["db_name"]]
    docs = []

    cursor = user_db["captured_images"].find()
    async for d in cursor:
        d["_id"] = str(d["_id"])

        # ✅ FORCE NUMERIC TYPES (FIXES 0,1,2 SORTING)
        try:
            d["stream_id"] = int(d.get("stream_id", 0))
        except Exception:
            d["stream_id"] = 0
        try:
            d["class_id"] = int(d.get("class_id", 0))
        except Exception:
            d["class_id"] = 0

        # ✅ BOOLEAN SAFETY
        d["is_verified"] = bool(d.get("is_verified", False))

        # ✅ IMAGE URL FIX
        if d.get("image_path"):
            d["image_url"] = d["image_path"].replace("../data", "/static-data")
        else:
            d["image_url"] = None

        # ✅ GUARANTEED DATE & TIME EXTRACTION
        ts = d.get("timestamp")
        dt = None
        try:
            # Case 1: Unix timestamp (int/float)
            if isinstance(ts, (int, float)):
                dt = datetime.utcfromtimestamp(ts)
            # Case 2: ISO string from DeepStream
            elif isinstance(ts, str):
                clean_ts = ts.replace("Z", "").split(".")[0]
                dt = datetime.strptime(clean_ts, "%Y-%m-%dT%H:%M:%S")
            # Case 3: Already datetime object
            elif isinstance(ts, datetime):
                dt = ts
        except Exception as e:
            print("⚠️ Timestamp parsing failed:", ts, e)

        # ✅ ALWAYS SEND DATE & TIME
        if dt:
            d["date"] = dt.strftime("%Y-%m-%d")
            d["time"] = dt.strftime("%H:%M:%S")
        else:
            d["date"] = ""
            d["time"] = ""

        docs.append(d)

    # ✅ SERVER-SIDE NUMERIC SORT (FINAL FIX)
    docs.sort(key=lambda x: (x["stream_id"], x["class_id"]))

    return {"images": docs}


# ---------------- DYNAMIC UPDATE & DELETE ----------------
@app.put("/images/{image_id}")
async def update_image(
    image_id: str,
    data: dict = Body(...),
    user=Depends(get_current_user),
):
    user_db = client[user["db_name"]]

    # Protect system fields
    blocked = {"_id", "image_path", "image_url", "timestamp"}
    clean = {k: v for k, v in data.items() if k not in blocked}

    await user_db["captured_images"].update_one(
        {"_id": ObjectId(image_id)},
        {"$set": clean},
    )
    return {"message": "Updated"}


@app.delete("/images/{image_id}")
async def delete_image(image_id: str, user=Depends(get_current_user)):
    user_db = client[user["db_name"]]

    await user_db["captured_images"].delete_one({"_id": ObjectId(image_id)})
    return {"message": "Deleted"}
