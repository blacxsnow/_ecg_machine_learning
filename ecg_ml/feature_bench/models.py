"""Model wrappers for the ECG feature-detection benchmark."""

from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .datasets import fixed_length, resample_signal

MODEL_ROOT = Path(
    os.environ.get("ECG_FEATURE_MODEL_ROOT", str(Path.home() / ".cache" / "ecg_feature_models"))
)
YOLO_ROOT = MODEL_ROOT / "YOLO1D"
SEMISEG_ROOT = MODEL_ROOT / "semi-seg-ecg"


@dataclass
class Feature:
    model: str
    feature: str
    lead: str
    time_ms: float
    confidence: float | None = None
    sample: int | None = None
    native_sample: int | None = None
    native_fs: float | None = None
    note: str = ""

    def to_row(self) -> dict:
        return {
            "model": self.model,
            "feature": self.feature,
            "lead": self.lead,
            "time_ms": self.time_ms,
            "confidence": self.confidence,
            "sample": self.sample,
            "native_sample": self.native_sample,
            "native_fs": self.native_fs,
            "note": self.note,
        }


class BaseModel:
    name = "base"
    kind = "conventional"
    supports_delineation = False
    supports_rpeaks = False

    def describe(self) -> dict:
        return {
            "model": self.name,
            "kind": self.kind,
            "supports_delineation": self.supports_delineation,
            "supports_rpeaks": self.supports_rpeaks,
        }

    def predict(self, signal: np.ndarray, fs: float, lead: str) -> list[Feature]:
        raise NotImplementedError


def _feature(
    model: str,
    feature: str,
    lead: str,
    sample: float,
    fs: float,
    confidence: float | None = None,
    native_fs: float | None = None,
    note: str = "",
) -> Feature:
    time_ms = float(sample) * 1000.0 / float(fs)
    return Feature(
        model=model,
        feature=feature,
        lead=lead,
        time_ms=time_ms,
        confidence=None if confidence is None else float(confidence),
        sample=int(round(time_ms * fs / 1000.0)),
        native_sample=int(round(sample)),
        native_fs=float(native_fs if native_fs is not None else fs),
        note=note,
    )


class NeuroKit2Model(BaseModel):
    name = "neurokit2"
    kind = "conventional"
    supports_delineation = True
    supports_rpeaks = True

    def predict(self, signal, fs, lead):
        import neurokit2 as nk

        features: list[Feature] = []
        cleaned = nk.ecg_clean(signal, sampling_rate=float(fs), method="neurokit")
        _, peak_info = nk.ecg_peaks(
            cleaned, sampling_rate=float(fs), method="neurokit"
        )
        rpeaks = np.asarray(peak_info["ECG_R_Peaks"], dtype=float)
        finite = rpeaks[np.isfinite(rpeaks)]
        valid = finite[(finite >= 0) & (finite < len(cleaned))]
        self.last_diagnostics = {
            "n_rpeaks": int(valid.size),
            "n_nonfinite": int(rpeaks.size - finite.size),
            "n_out_of_range": int(finite.size - valid.size),
            "rpeak_error": "",
            "delineation_error": "",
            "error": "",
        }
        for sample in valid:
            features.append(_feature(self.name, "R_peak", lead, sample, fs))
        try:
            _, delineation = nk.ecg_delineate(
                cleaned,
                valid.astype(int),
                sampling_rate=float(fs),
                method="dwt",
            )
        except Exception as exc:
            self.last_diagnostics["delineation_error"] = type(exc).__name__
            delineation = {}
        mapping = {
            "ECG_P_Onsets": "P_onset",
            "ECG_P_Offsets": "P_offset",
            "ECG_R_Onsets": "QRS_onset",
            "ECG_R_Offsets": "QRS_offset",
            "ECG_T_Onsets": "T_onset",
            "ECG_T_Offsets": "T_offset",
            "ECG_P_Peaks": "P_peak",
            "ECG_T_Peaks": "T_peak",
        }
        for key, feature in mapping.items():
            values = delineation.get(key)
            if values is None:
                continue
            for sample in np.asarray(values, dtype=float):
                if np.isfinite(sample):
                    features.append(_feature(self.name, feature, lead, sample, fs))
        return features


class WfdbXQRSModel(BaseModel):
    name = "wfdb_xqrs"
    kind = "conventional"
    supports_rpeaks = True

    def predict(self, signal, fs, lead):
        import wfdb.processing as wp

        peaks = wp.xqrs_detect(
            sig=np.asarray(signal, dtype=np.float64),
            fs=float(fs),
            verbose=False,
        )
        return [
            _feature(self.name, "R_peak", lead, sample, fs)
            for sample in np.asarray(peaks, dtype=float)
            if np.isfinite(sample)
        ]


class WfdbGQRSModel(BaseModel):
    name = "wfdb_gqrs"
    kind = "conventional"
    supports_rpeaks = True

    def predict(self, signal, fs, lead):
        import wfdb.processing as wp

        peaks = wp.gqrs_detect(
            sig=np.asarray(signal, dtype=np.float64),
            fs=float(fs),
        )
        return [
            _feature(self.name, "R_peak", lead, sample, fs)
            for sample in np.asarray(peaks, dtype=float)
            if np.isfinite(sample)
        ]


class HeartPyModel(BaseModel):
    name = "heartpy"
    kind = "conventional"
    supports_rpeaks = True

    def predict(self, signal, fs, lead):
        import warnings

        import heartpy as hp

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            working, _ = hp.process(np.asarray(signal, dtype=np.float64), float(fs))
        peaks = working.get("peaklist", [])
        return [
            _feature(self.name, "R_peak", lead, int(sample), fs)
            for sample in peaks
            if 0 <= int(sample) < len(signal)
        ]


class BioSPPyModel(BaseModel):
    name = "biosppy"
    kind = "conventional"
    supports_rpeaks = True

    def predict(self, signal, fs, lead):
        from biosppy.signals.ecg import ecg as bio_ecg

        result = bio_ecg(
            signal=np.asarray(signal, dtype=np.float64),
            sampling_rate=float(fs),
            show=False,
        )
        return [
            _feature(self.name, "R_peak", lead, int(sample), fs)
            for sample in np.asarray(result["rpeaks"], dtype=int)
            if 0 <= int(sample) < len(signal)
        ]


class OpenECGModel(BaseModel):
    name = "openecg"
    kind = "pretrained_dl"
    supports_delineation = True
    supports_rpeaks = True

    def __init__(self):
        self._codec = None

    def _get_codec(self):
        if self._codec is None:
            from openecg.deploy import OnnxCodec

            self._codec = OnnxCodec()
        return self._codec

    def predict(self, signal, fs, lead):
        import openecg
        from openecg.eval import SUPER_P, SUPER_QRS, SUPER_T, SUPER_PACED_QRS

        signal_500 = resample_signal(signal, fs, 500.0)
        codec = openecg.encode(signal_500, fs=500, model=self._get_codec(), lead_id=0)
        features: list[Feature] = []
        names = {
            SUPER_P: "P",
            SUPER_QRS: "QRS",
            SUPER_PACED_QRS: "QRS",
            SUPER_T: "T",
        }
        for start, end, cls in codec.events("frame"):
            wave = names.get(int(cls))
            if wave is None:
                continue
            features.append(_feature(self.name, f"{wave}_onset", lead, start, 500.0))
            features.append(_feature(self.name, f"{wave}_offset", lead, end, 500.0))
        self.last_diagnostics = {"rpeak_error": "", "n_rpeaks": 0, "error": ""}
        try:
            peaks = openecg.detect_qrs(signal_500, fs=500)
            peaks = np.asarray(peaks, dtype=float)
            peaks = peaks[np.isfinite(peaks)]
            self.last_diagnostics["n_rpeaks"] = int(peaks.size)
            for sample in peaks:
                features.append(_feature(self.name, "R_peak", lead, sample, 500.0))
        except Exception as exc:
            self.last_diagnostics["rpeak_error"] = type(exc).__name__
        return features


class Yolo1DModel(BaseModel):
    name = "yolo1d"
    kind = "pretrained_dl"
    supports_delineation = True

    def __init__(self):
        self._trainer = None
        self._thresholds = {}

    def _load(self):
        if self._trainer is not None:
            return
        import json

        sys.path.insert(0, str(YOLO_ROOT / "src"))
        from yolo_1d import Trainer, read_settings

        weights = YOLO_ROOT / "weights/ecg"
        settings = read_settings(str(weights / "args.yaml"))
        settings.dataset = None
        trainer = Trainer(settings)
        trainer.load_checkpoint(str(weights / "best.pt"))
        self._trainer = trainer
        thresholds = json.loads((weights / "thresholds.json").read_text())
        self._thresholds = {int(cls): thresholds[name]["conf"] for cls, name in enumerate(["P", "QRS", "T"])}

    def predict(self, signal, fs, lead):
        import torch

        self._load()
        signal_500 = resample_signal(signal, fs, 500.0)
        signal_500 = fixed_length(signal_500, 5000)
        signal_500 = (signal_500 - signal_500.mean()) / (signal_500.std() + 1e-8)
        tensor = torch.from_numpy(signal_500.astype(np.float32))[None, :]
        detections = self._trainer.predict(tensor, conf=0.0)[0].detach().cpu().numpy()
        features: list[Feature] = []
        names = {0: "P", 1: "QRS", 2: "T"}
        for start, end, confidence, cls in detections:
            cls = int(cls)
            if cls not in names:
                continue
            if confidence < self._thresholds.get(cls, 0.0):
                continue
            wave = names[cls]
            features.append(
                _feature(self.name, f"{wave}_onset", lead, start, 500.0, confidence)
            )
            features.append(
                _feature(self.name, f"{wave}_offset", lead, end, 500.0, confidence)
            )
        return features


class SemiSegModel(BaseModel):
    name = "semiseg"
    kind = "pretrained_dl"
    supports_delineation = True

    def __init__(self):
        self._model = None

    def _load(self):
        if self._model is not None:
            return
        import torch
        import yaml

        sys.path.insert(0, str(SEMISEG_ROOT / "src"))
        from models.backbones.resnet import resnet18
        from models.decode_heads.fcn_head import FCNHead
        from models.encoder_decoder import EncoderDecoder

        config = yaml.safe_load((SEMISEG_ROOT / "configs/base/resnet18/scratch.yaml").read_text())
        model = EncoderDecoder(
            backbone=resnet18(**config["backbone"]["resnet18"]),
            decode_head=FCNHead(**config["decode_head"]["FCNHead"]),
            decode_head_loss=torch.nn.CrossEntropyLoss(),
        )
        checkpoint = torch.load(
            SEMISEG_ROOT / "checkpoints/resnet18_supervised.pth",
            map_location="cpu",
            weights_only=False,
        )
        state = checkpoint["model"]
        for key in list(state):
            if key.startswith("auxiliary_head"):
                del state[key]
        model.load_state_dict(state)
        model.eval()
        if torch.cuda.is_available():
            model = model.cuda()
        self._model = model

    def predict(self, signal, fs, lead):
        import torch
        from scipy.signal import butter, sosfiltfilt

        self._load()
        signal_250 = resample_signal(signal, fs, 250.0)
        if len(signal_250) > 20:
            sos = butter(4, [0.67, 40], btype="bandpass", fs=250, output="sos")
            signal_250 = sosfiltfilt(sos, signal_250)
        signal_250 = fixed_length(signal_250, 2500)
        signal_250 = (signal_250 - signal_250.mean()) / (signal_250.std() + 1e-8)
        tensor = torch.from_numpy(signal_250.astype(np.float32))[None, None, :]
        if torch.cuda.is_available():
            tensor = tensor.cuda()
        with torch.no_grad():
            logits = self._model(tensor, return_loss=False)["seg_logits"]
            probabilities = torch.softmax(logits, dim=1)[0].cpu().numpy()
        classes = probabilities.argmax(axis=0)
        features: list[Feature] = []
        names = {1: "P", 2: "QRS", 3: "T"}
        for cls, wave in names.items():
            mask = classes == cls
            if not mask.any():
                continue
            edges = np.diff(np.r_[False, mask, False].astype(int))
            starts = np.where(edges == 1)[0]
            ends = np.where(edges == -1)[0]
            for start, end in zip(starts, ends):
                confidence = float(probabilities[cls, start:end].mean())
                features.append(
                    _feature(self.name, f"{wave}_onset", lead, start, 250.0, confidence)
                )
                features.append(
                    _feature(self.name, f"{wave}_offset", lead, end, 250.0, confidence)
                )
        return features


MODEL_CLASSES = {
    "neurokit2": NeuroKit2Model,
    "wfdb_xqrs": WfdbXQRSModel,
    "wfdb_gqrs": WfdbGQRSModel,
    "heartpy": HeartPyModel,
    "biosppy": BioSPPyModel,
    "openecg": OpenECGModel,
    "yolo1d": Yolo1DModel,
    "semiseg": SemiSegModel,
}

CONVENTIONAL_MODELS = ["neurokit2", "wfdb_xqrs", "wfdb_gqrs", "heartpy", "biosppy"]
DELINEATION_MODELS = ["neurokit2", "openecg", "yolo1d", "semiseg"]
RPEAK_MODELS = ["neurokit2", "wfdb_xqrs", "wfdb_gqrs", "heartpy", "biosppy", "openecg"]


def build_model(name: str) -> BaseModel:
    return MODEL_CLASSES[name]()
