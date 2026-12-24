# Redbox sources and model provenance

These first-party sources describe the components. Redbox's time gates, angle thresholds, pairing rules and review workflow are project choices. None of the model benchmarks measure cheating.

The [proposed MVP](PRD.md) uses one vision model and one editable exam prompt. The models listed below document the current prototype. The live test uses Qwen3.6-27B-AWQ plus local geometry and phone detection.

## Local inference in the existing prototype

- [YOLOX by Megvii](https://github.com/Megvii-BaseDetection/YOLOX) supplies the YOLOX-S object detector. [Release 0.1.1rc0](https://github.com/Megvii-BaseDetection/YOLOX/releases/tag/0.1.1rc0) hosts the exact [ONNX model](https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_s.onnx). Redbox follows the project's [inference example](https://github.com/Megvii-BaseDetection/YOLOX/blob/main/demo/ONNXRuntime/onnx_inference.py) and [COCO class order](https://github.com/Megvii-BaseDetection/YOLOX/blob/main/yolox/data/datasets/coco_classes.py). It decodes the raw grids, multiplies objectness by the cell phone class score and suppresses overlapping boxes. See the [project license](licenses/YOLOX.txt).
- Intel's [Open Model Zoo](https://github.com/openvinotoolkit/open_model_zoo) provides [face-detection-retail-0004](https://docs.openvino.ai/2023.3/omz_models_model_face_detection_retail_0004.html) and [head-pose-estimation-adas-0001](https://docs.openvino.ai/2023.3/omz_models_model_head_pose_estimation_adas_0001.html). The [interactive face detection example](https://docs.openvino.ai/2023.3/omz_demos_interactive_face_detection_demo_cpp.html) describes chaining a detector and head pose network. Live review uses yaw and pitch from the same pose inference. The local baseline still uses yaw only. It runs no recognition, emotion, age or demographic classifier.
- The [face model manifest](https://github.com/openvinotoolkit/open_model_zoo/blob/master/models/intel/face-detection-retail-0004/model.yml) and [pose model manifest](https://github.com/openvinotoolkit/open_model_zoo/blob/master/models/intel/head-pose-estimation-adas-0001/model.yml) specify the source files, checksums and [license](licenses/OpenModelZoo.txt). The bundled XML/BIN pairs came from Intel's 2023.0 FP16 model store. Their SHA-384 digests matched both published manifests at acquisition.
- The [MediaPipe face landmark model](https://storage.googleapis.com/mediapipe-assets/face_landmark.tflite) runs locally via OpenVINO. See the [input graph](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/modules/face_landmark/face_landmark_cpu.pbtxt), [landmark connections](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/python/solutions/face_mesh_connections.py) and [MediaPipe project license](licenses/MediaPipe.txt). The SHA-256 pin records the downloaded file. Redbox measures lip separation relative to mouth width. Cycle thresholds and camera movement checks are application heuristics.
- [OpenCV video capture](https://docs.opencv.org/4.x/d4/d15/group__videoio__flags__base.html) provides FFmpeg-backed network and file decoding and local device access. [MediaMTX](https://github.com/bluenviron/mediamtx) and [FFmpeg](https://ffmpeg.org/ffmpeg.html) were used as a test publisher and relay. They are unnecessary for normal Redbox startup.

## Comparing public implementations

These are design references. RedBox uses its existing models. None of these projects' datasets, weights or code were imported.

| Source examined | What it does | RedBox choice |
| --- | --- | --- |
| [DetectSus front camera](https://github.com/noelmathen/DetectSus---Real-Time-Malpractice-Detection-System-in-Classrooms-using-Computer-Vision/blob/c3c655d499b8d712275164d89d96e632e456d929/ML/front.py#L88-L146) | Compares head and shoulder positions for leaning and wrist distances across people for possible exchanges. | Ask for a visible target page or paper moving between hands. Close seating or wrists alone are ambiguous. |
| [AI Exam Surveillance pose logic](https://github.com/ShashankJangid/ai-exam-surveillance/blob/1da5e09418c9db1559c1918e08aaa5a6bcc69943/src/pose_analyzer.py#L42-L104) and [timing rules](https://github.com/ShashankJangid/ai-exam-surveillance/blob/1da5e09418c9db1559c1918e08aaa5a6bcc69943/src/rules_engine.py#L41-L89) | Relates head position to shoulders, calibrates per track and accumulates observations over frames. | Calibrate pitch per temporary track at the current desk and use elapsed time. Repeated dips widen the scene window only. |
| [Invigilo development report](https://github.com/chandan-srinivas29031998/Invigilo/blob/276dbcc59646862e7f0c32267da3dce87493dd40/README.md#L25-L82) | The authors describe false alerts from downward poses and difficulty distinguishing writing from phone use by wrist position. | Require visible manipulation and separate changes in the hand area. Keep phone confirmation independent. |
| [Exam behavior classifier](https://github.com/MunkhbayarA/exam-cheating-detection/blob/bf69a1de62314d7c4bca54c988e1bae722ef55e0/src/inference.py#L31-L57) | Samples a short clip at uniform intervals around a central crop. | Preserve both desks in time-ordered views so the reviewer can assess a handoff or a sheet facing a neighbor. |
| [VSDLM mouth classifier demo](https://github.com/PINTO0309/VSDLM/blob/e666513fdcdb1811dc77bb127108f08c5fc08645/demo_vsdlm.py#L1441-L1459) and [Tao et al., INTERSPEECH 2015](https://www.isca-archive.org/interspeech_2015/tao15_interspeech.pdf) | VSDLM classifies mouth crops as open or closed. Tao and colleagues combine motion and geometry over time. | Check partial opening and closing against relative lip motion. A single open mouth is insufficient. |
| [Chong et al., CVPR 2020](https://arxiv.org/abs/2003.02501) | Uses scene context and head information over time and accounts for targets outside the image. | Require a visible action or object. The prototype does not estimate gaze targets or verify speech. |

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
