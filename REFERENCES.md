# Redbox sources and model provenance

These first-party sources describe the components. Redbox's time gates, angle thresholds, pairing rules and review workflow are project choices. None of the model benchmarks measure cheating.

The [proposed MVP](PRD.md) uses one vision model and one editable exam prompt. The models listed below document the current prototype. The live test uses Qwen3.6-27B-AWQ plus local geometry and phone detection.

## Local inference in the existing prototype

- [YOLOX by Megvii](https://github.com/Megvii-BaseDetection/YOLOX) supplies the YOLOX-S object detector. [Release 0.1.1rc0](https://github.com/Megvii-BaseDetection/YOLOX/releases/tag/0.1.1rc0) hosts the exact [ONNX model](https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_s.onnx). Redbox follows the project's [inference example](https://github.com/Megvii-BaseDetection/YOLOX/blob/main/demo/ONNXRuntime/onnx_inference.py) and [COCO class order](https://github.com/Megvii-BaseDetection/YOLOX/blob/main/yolox/data/datasets/coco_classes.py). It decodes the raw grids, multiplies objectness by the cell phone class score and suppresses overlapping boxes. See the [project license](licenses/YOLOX.txt).
- Intel's [Open Model Zoo](https://github.com/openvinotoolkit/open_model_zoo) provides [face-detection-retail-0004](https://docs.openvino.ai/2023.3/omz_models_model_face_detection_retail_0004.html) and [head-pose-estimation-adas-0001](https://docs.openvino.ai/2023.3/omz_models_model_head_pose_estimation_adas_0001.html). The [interactive face detection example](https://docs.openvino.ai/2023.3/omz_demos_interactive_face_detection_demo_cpp.html) describes chaining a detector and head pose network. Redbox uses yaw only. It runs no recognition, emotion, age or demographic classifier.
- The [face model manifest](https://github.com/openvinotoolkit/open_model_zoo/blob/master/models/intel/face-detection-retail-0004/model.yml) and [pose model manifest](https://github.com/openvinotoolkit/open_model_zoo/blob/master/models/intel/head-pose-estimation-adas-0001/model.yml) specify the source files, checksums and [license](licenses/OpenModelZoo.txt). The bundled XML/BIN pairs came from Intel's 2023.0 FP16 model store. Their SHA-384 digests matched both published manifests at acquisition.
- The [MediaPipe face landmark model](https://storage.googleapis.com/mediapipe-assets/face_landmark.tflite) runs locally via OpenVINO. See the [input graph](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/modules/face_landmark/face_landmark_cpu.pbtxt), [landmark connections](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/python/solutions/face_mesh_connections.py) and [MediaPipe project license](licenses/MediaPipe.txt). The SHA-256 pin records the downloaded file. Redbox measures lip separation relative to mouth width. Cycle thresholds and camera movement checks are application heuristics.
- [OpenCV video capture](https://docs.opencv.org/4.x/d4/d15/group__videoio__flags__base.html) provides FFmpeg-backed network and file decoding and local device access. [MediaMTX](https://github.com/bluenviron/mediamtx) and [FFmpeg](https://ffmpeg.org/ffmpeg.html) were used as a test publisher and relay. They are unnecessary for normal Redbox startup.

## Optional cloud processing

[OpenAI quickstart](https://developers.openai.com/api/docs/quickstart), [image input guide](https://developers.openai.com/api/docs/guides/images-vision) and [GPT-6.3 Astra model page](https://developers.openai.com/api/docs/models/gpt-6.3-astra) inform the opt-in description feature. Review [provider data controls](https://developers.openai.com/api/docs/guides/your-data) and [use policies](https://openai.com/policies/usage-policies/) before approving any use with real footage. No API output decides an academic outcome.

## Interface and assets

[Inter](https://github.com/google/fonts/tree/main/ofl/inter) is bundled under the [OFL](licenses/Inter.txt). SVG icons use [Lucide](https://github.com/lucide-icons/lucide) with [notices](licenses/Lucide.txt). The Redbox mark is original SVG. The [classroom scenes](demo/prompts.md) are generated fixtures, with no imported student records or CCTV datasets.

## Integrity and distribution

[Model hashes](models.sha256) are local SHA-256 pins for future integrity checks. The older YOLOX release did not list an independent digest in GitHub's release API. Its download URL and 35,858,002-byte size matched the release metadata. The local pin does not attest to the original training data. Runtime and test wheels are separately pinned with hashes in `requirements.txt` and `requirements-dev.txt`. Check downstream obligations and provider terms before commercial redistribution.

## Camera setup and planned work

- [F-Droid listing](https://f-droid.org/packages/com.github.digitallyrefined.androidipcamera/) and [Android IP Camera](https://github.com/DigitallyRefined/android-ip-camera) document the proposed Android source, stream settings and certificate options. The OPPO was tested using IP Webcam on Wi-Fi and USB.
- [ONVIF Profile T](https://www.onvif.org/profiles/profile-t/) informs future interoperability checks. Redbox currently expects a supplied stream URL. It does not implement ONVIF device discovery.
- [Qwen3-VL-4B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct) is the default when self-hosted review is enabled without a model override. The Runpod console uses [QuantTrio's AWQ release of Qwen3.6-27B](https://huggingface.co/QuantTrio/Qwen3.6-27B-AWQ) with vLLM 0.35.0 on one A40. On December 24, 2026, three sequential requests through the Redbox review endpoint over SSH returned descriptions in 5.62 s (phone), 6.56 s (pair) and 5.47 s (turn). These were synthetic three-crop examples after server startup. They measure review response times only. See [the live checks](VERIFICATION.md) for camera results. Real-world accuracy remains untested.
