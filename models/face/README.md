# Face Vision HUD — Real Camera Setup

The Vision HUD uses the computer's local camera, OpenCV YuNet face detection,
and OpenCV SFace face embeddings. Processing is local; camera frames are not
written to disk. Only opt-in identity labels and numerical face templates are
stored in:

~/.local/share/aeros_hud/face_identities.sqlite3

## Install

From the repository root:

~~~bash
python3 -m pip install -r requirements-vision.txt
python3 scripts/download_face_models.py
~~~

The two ONNX model files are downloaded from the OpenCV Zoo project into this
directory. They are intentionally not committed to Git.

## Run

~~~bash
python app.py
~~~

Open **11 VISION HUD**, choose camera device 0, and select **START LIVE CAMERA**.
On most Ubuntu laptops, the built-in webcam is /dev/video0 (device index 0).
If it is not found, try another camera index and verify that the user has
permission to access /dev/video*.

## Enrollment and identification

1. Start the live camera.
2. Select **ENROLL FACE**.
3. Enter the person's label and confirm that they explicitly consent.
4. Keep only that person in frame until the capture counter completes.
5. The numerical template is stored locally. Later frames are compared against
   the enrolled templates; unrecognized faces are labeled **UNKNOWN**.
6. Select a database entry and use **DELETE SUBJECT** to remove its template.

The match threshold is a cosine-similarity threshold. The default follows the
OpenCV SFace sample threshold (0.363); tune it for the camera, lighting, and
enrollment conditions. A threshold is not a calibrated probability.

## Current scope and limitations

- YuNet face detection + SFace feature extraction and cosine matching.
- Multiple faces per frame and lightweight IoU-based temporal track IDs.
- Local SQLite enrollment store; no cloud service and no raw image archive.
- Enrollment collects 24 quality-gated frames over several seconds from one live session and averages the embeddings.
- No liveness / anti-spoofing, demographic fairness validation, access-control
  decision logic, or production biometric security hardening is implemented.
- Similarity scores are not proof of identity. Use only for consented testing
  and non-critical workflows; do not use a match alone for access, employment,
  attendance penalties, law enforcement, or other consequential decisions.

OpenCV Zoo model licensing and attribution should be reviewed before commercial
redistribution of the model files or a product built around them.
