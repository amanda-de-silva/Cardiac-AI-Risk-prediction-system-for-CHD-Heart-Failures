"""
LVH model loading, preprocessing, ONNX inference, and Grad-CAM++ XAI.
"""

import cv2
import numpy as np
import base64
import torch
import torch.nn as nn
import torchvision.transforms as T
import onnxruntime as ort
from pathlib import Path

# ── Paths (relative to project root — adjust if needed) ─────
BASE_DIR      = Path(__file__).resolve().parents[3]  # cardiac_ai_system/
MODEL_DIR     = BASE_DIR / "backend" / "models"
MODEL_PATH    = MODEL_DIR / "x3d_lvh.onnx"
PT_MODEL_PATH = MODEL_DIR / "best_x3d_weighted.pth"

# ── Constants ────────────────────────────────────────────────
NUM_FRAMES    = 16
FRAME_SIZE    = 224
LVH_THRESHOLD = 0.37
MEAN = [0.43216, 0.394666, 0.37645]
STD  = [0.22803,  0.22145, 0.216989]

# ── Load ONNX model ──────────────────────────────────────────
print("Loading LVH ONNX model…")
try:
    ort_session = ort.InferenceSession(str(MODEL_PATH))
    LVH_MODEL_LOADED = True
    print("✅ LVH ONNX model loaded")
except Exception as e:
    ort_session = None
    LVH_MODEL_LOADED = False
    print(f"⚠️  LVH ONNX model not found: {e}")

# ── Lazy PyTorch model for Grad-CAM++ ────────────────────────
_pt_model = None

def get_pt_model():
    global _pt_model
    if _pt_model is not None:
        return _pt_model
    print("Loading LVH PyTorch model for Grad-CAM++…")
    model = torch.hub.load("facebookresearch/pytorchvideo", "x3d_m", pretrained=False)
    in_features = model.blocks[-1].proj.in_features
    model.blocks[-1].proj = nn.Sequential(
        nn.Linear(in_features, 128), nn.ReLU(),
        nn.Dropout(0.5), nn.Linear(128, 2)
    )
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.load_state_dict(torch.load(str(PT_MODEL_PATH), map_location=device))
    model = model.to(device).eval()
    _pt_model = model
    print(f"✅ LVH PyTorch model loaded on {device}")
    return _pt_model


def preprocess_video(video_path):
    """Returns (numpy_tensor (1,C,T,H,W), raw_frames list)."""
    cap = cv2.VideoCapture(video_path)
    frames = []
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    cap.release()
    if not frames:
        raise ValueError("Empty or unreadable video file")
    indices    = np.linspace(0, len(frames) - 1, NUM_FRAMES).astype(int)
    raw_frames = [cv2.resize(frames[i], (FRAME_SIZE, FRAME_SIZE)) for i in indices]
    processed  = [(f.astype(np.float32) / 255.0 - MEAN) / STD for f in raw_frames]
    tensor     = np.stack(processed)                        # (T,H,W,C)
    tensor     = np.transpose(tensor, (3, 0, 1, 2))         # (C,T,H,W)
    tensor     = np.expand_dims(tensor, 0).astype(np.float32)  # (1,C,T,H,W)
    return tensor, raw_frames


def run_onnx_predict(video_path):
    """Fast ONNX inference. Returns lvh_prob, prediction, confidence."""
    if not LVH_MODEL_LOADED:
        raise RuntimeError("ONNX model not loaded")
    tensor, _ = preprocess_video(video_path)
    input_name = ort_session.get_inputs()[0].name
    logits     = ort_session.run(None, {input_name: tensor})[0][0]
    exp_l = np.exp(logits - np.max(logits))
    probs = exp_l / exp_l.sum()
    lvh_prob   = float(probs[1])
    prediction = int(lvh_prob >= LVH_THRESHOLD)
    confidence = round(float(max(probs)) * 100, 2)
    return lvh_prob, prediction, confidence


class GradCAMPlusPlus3D:
    """
    Registers hooks once and removes them after each generate() call,
    so the class is safe to re-instantiate or call multiple times.
    """
    def __init__(self, model, target_layer):
        self.model       = model
        self.gradients   = None
        self.activations = None
        self._fwd_handle = target_layer.register_forward_hook(self._save_activation)
        self._bwd_handle = target_layer.register_full_backward_hook(self._save_gradient)

    def _save_activation(self, module, inp, out):
        self.activations = out.detach()

    def _save_gradient(self, module, grad_in, grad_out):
        self.gradients = grad_out[0].detach()

    def remove_hooks(self):
        self._fwd_handle.remove()
        self._bwd_handle.remove()

    def generate(self, clip, target_class):
        self.model.zero_grad()
        output = self.model(clip)
        score  = output[0, target_class]
        score.backward()

        grads = self.gradients   # (1, C, T, H, W)
        acts  = self.activations  # (1, C, T, H, W)

        g2    = grads ** 2
        g3    = grads ** 3
        denom = 2.0 * g2 + (acts * g3).sum(dim=(2, 3, 4), keepdim=True) + 1e-7
        alpha = g2 / denom
        relu_g = torch.relu(score.exp() * grads)
        w      = (alpha * relu_g).sum(dim=(2, 3, 4), keepdim=True)  # (1, C, 1, 1, 1)
        cam    = torch.relu((w * acts).sum(dim=1, keepdim=True))     # (1, 1, T, H, W)

        # Shape: (T, H, W) — always 3-D regardless of spatial size
        cam_np = cam.squeeze().detach().cpu().numpy()
        if cam_np.ndim == 2:          # edge case: T=1 squeezed away
            cam_np = cam_np[np.newaxis, ...]

        probs = torch.softmax(output, dim=1)[0].detach().cpu().numpy()
        return cam_np, probs


def run_gradcam(video_path):
    """
    Grad-CAM++ on PyTorch model.
    Returns: heatmaps (list[str b64]), frame_importance (list[float]),
             top3_idx (list[int]), probs (list[float])
    """
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model  = get_pt_model()

    transform = T.Compose([
        T.ToPILImage(),
        T.Resize((FRAME_SIZE, FRAME_SIZE)),
        T.ToTensor(),
        T.Normalize(mean=MEAN, std=STD),
    ])

    # ── Read video ───────────────────────────────────────────
    cap = cv2.VideoCapture(video_path)
    raw_all = []
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        raw_all.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    cap.release()
    if not raw_all:
        raise RuntimeError("Empty video")

    idx        = np.linspace(0, len(raw_all) - 1, NUM_FRAMES).astype(int)
    raw_frames = [cv2.resize(raw_all[i], (FRAME_SIZE, FRAME_SIZE)) for i in idx]

    # ── Build clip tensor: (1, C, T, H, W) ──────────────────
    clip = (torch.stack([transform(f) for f in raw_frames])  # (T, C, H, W)
              .permute(1, 0, 2, 3)                            # (C, T, H, W)
              .unsqueeze(0)                                   # (1, C, T, H, W)
              .to(device))

    # ── Quick forward pass to choose target class ────────────
    with torch.no_grad():
        logits_check   = model(clip)
        lvh_prob_check = torch.softmax(logits_check, dim=1)[0][1].item()
    target_cls = 1 if lvh_prob_check >= LVH_THRESHOLD else 0

    # ── Grad-CAM++ — fresh hooks every call ──────────────────
    target_layer = model.blocks[4].res_blocks[-1].branch2.conv_b
    cam_engine   = GradCAMPlusPlus3D(model, target_layer)

    try:
        # clip needs grad for backward; clone so original stays clean
        clip_grad = clip.clone().requires_grad_(True)
        cam_3d, probs_arr = cam_engine.generate(clip_grad, target_cls)
    finally:
        cam_engine.remove_hooks()   # always remove, even on exception

    # ── Normalise CAM to [0, 1] ──────────────────────────────
    cam_min, cam_max = cam_3d.min(), cam_3d.max()
    cam_3d = (cam_3d - cam_min) / (cam_max - cam_min + 1e-8)

    # cam_3d shape is (T, Ht, Wt) where Ht/Wt are feature-map spatial dims
    # frame_importance = mean activation per temporal frame
    frame_importance = cam_3d.mean(axis=(1, 2)).tolist()           # (T,)
    top3_idx         = np.argsort(frame_importance)[-3:][::-1].tolist()

    # ── Build blended heatmap overlays ───────────────────────
    heatmap_b64 = []
    for fi in range(NUM_FRAMES):
        cam_r   = cv2.resize(cam_3d[fi].astype(np.float32), (FRAME_SIZE, FRAME_SIZE))
        hmap    = cv2.applyColorMap(np.uint8(255 * cam_r), cv2.COLORMAP_JET)
        hmap    = cv2.cvtColor(hmap, cv2.COLOR_BGR2RGB)
        blended = cv2.addWeighted(raw_frames[fi], 0.50, hmap, 0.50, 0)
        _, buf  = cv2.imencode(".png", cv2.cvtColor(blended, cv2.COLOR_RGB2BGR))
        heatmap_b64.append(base64.b64encode(buf).decode("utf-8"))

    return heatmap_b64, frame_importance, top3_idx, probs_arr.tolist()
