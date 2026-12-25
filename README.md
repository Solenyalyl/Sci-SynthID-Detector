# Sci-SynthID Detector · v12

**English** · [简体中文](./README.zh-CN.md)

**Offline pixel screening and C2PA verification for scientific figures** · CPU inference · Noncommercial research

[Download v12.0.0](https://github.com/Solenyalyl/Sci-SynthID-Detector/releases/download/v12.0.0/Sci-SynthID-Detector-v12.zip) · [Quick start](#quick-start) · [Benchmarks](#benchmarks) · [Reading the results](#reading-the-results) · [Model changes](#model-changes) · [Credits and licensing](#credits-and-licensing)

This project builds on [gpt-image-synthid-detector](https://github.com/newideas99/gpt-image-synthid-detector/tree/5495e09c62dc26112f9a0e6cfab469f9a10f37e3) by **Jacob Ferrari ([newideas99](https://github.com/newideas99))**. We use v12 to identify this project’s release. We redesigned the pixel features, trained a new classifier and added an independent check for embedded C2PA credentials. The release includes inference code and model weights.

> **How to use the results**
>
> The local score cannot establish whether a SynthID watermark is present, identify the author or prove research misconduct. It does not represent a probability. The C2PA check verifies the signature and its binding to the file independently, so the two checks can disagree. If you have permission to upload the image, use [OpenAI’s verification page](https://openai.com/research/verify/) to check for OpenAI signals.

## Benchmarks

On **413 mixed-reference images**, false positives fell from 237 to 1. On **12 images checked individually with OpenAI’s verifier**, v12 classified 10 correctly, with **one false positive and one false negative**. The sets share nine images. Do not add their counts together. These results describe only the files evaluated here.

| Metric | Mixed · Baseline | Mixed · v12 | Verifier · Baseline | Verifier · v12 |
| :--- | ---: | ---: | ---: | ---: |
| Images | 413 | 413 | 12 | 12 |
| True positives (TP) | 16 | 21 | 4 | 8 |
| False positives (FP) | 237 | 1 | 2 | 1 |
| True negatives (TN) | 155 | 391 | 1 | 2 |
| False negatives (FN) | 5 | 0 | 5 | 1 |
| **Accuracy** | 41.40% | **99.76%** | 41.67% | **83.33%** |
| True positive rate (recall) | 76.19% | 100.00% | 44.44% | 88.89% |
| False positive rate | 60.46% | 0.26% | 66.67% | 33.33% |
| True negative rate (specificity) | 39.54% | 99.74% | 33.33% | 66.67% |
| False negative rate | 23.81% | 0.00% | 55.56% | 11.11% |
| Precision (PPV) | 6.32% | 95.45% | 66.67% | 88.89% |
| Negative predictive value (NPV) | 96.88% | 100.00% | 16.67% | 66.67% |
| F1 score | 11.68% | 97.67% | 53.33% | 88.89% |
| Balanced accuracy | 57.87% | 99.87% | 38.89% | 77.78% |
| Total errors | 242 | 1 | 7 | 2 |
| Accuracy gain | — | **58.35 pp** | — | **41.67 pp** |
| Relative error reduction | — | **99.59%** | — | **71.43%** |

[View aggregate metrics (CSV)](metrics.csv). Accuracy gains use unrounded values and are expressed in percentage points (pp). Relative error reduction equals the decrease in errors divided by the baseline error count. Both models use a whole-image score strictly greater than 0.5 for a positive result. C2PA results do not affect the scores or classifications.

### Scope and known errors

- **Mixed-reference set.** The 21 positive and 392 negative references comprise 321 Blender renders, 40 charts, two scientific renders of the same scene, 27 FLUX images, 15 GPT images and eight files that already had individual verifier results. Source labels are proxies. We reviewed results on this set during development, so it cannot serve as a fresh blind test.
- **Verifier set.** OpenAI’s verifier detected an OpenAI SynthID watermark in nine images and reported no detection in three. We supplemented the original eight with four targeted checks, one of which covered an image already in the mixed set. Targeted selection and the small number of negatives limit generalization. OpenAI supplied the verification results. We performed the model evaluation.
- **Largest gains.** False positives fell from 213/321 to 0/321 on Blender renders, from 8/40 to 0/40 on charts and from 2/2 to 0/2 on the two same-scene renders. Other scientific figures may behave differently.
- **Regressions and remaining errors.** One verifier-positive image fell from 0.889 to 0.318, turning a correct baseline result into a miss. One FLUX image with no detection by the verifier still scored 0.506. A verifier-positive scientific figure scored only 0.552, close to the threshold.

## Quick start

We tested CPU inference on Windows x64 with Python 3.10. Extract the release archive or clone the repository, then open a terminal in the directory containing `detect.py`. Installing dependencies requires internet access. You can run both checks offline afterward. Replace the sample paths with your own files.

**Windows PowerShell**

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe detect.py "D:\images\figure.png"
```

You can also drag one or more images onto `Check-Sci-v12.cmd`. The launcher prefers the local `.venv` environment.

**macOS and Linux** (untested, requires compatible builds of the pinned dependencies)

```bash
python3.10 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest -v
.venv/bin/python detect.py "figure.png"
```

With the virtual environment active, you can run either check separately or process several files at once.

```bash
python detect.py "figure.png" "photo.jpg"
python detect.py --json "figure.png" "photo.jpg" > results.jsonl
python detect.py --screen-only "figure.webp"
python detect.py --c2pa-only "figure.png"
```

The tool accepts single-frame PNG, JPEG and WebP images up to 160 MiB per file. Pillow’s large-image safeguards remain enabled. Pixel screening requires a short edge of at least 128 pixels and an aspect ratio of at most 12:1. The tool still attempts C2PA verification when the dimensions fall outside those limits. It reads transparent images as RGB without compositing a background. Use the original file when possible. Re-encoding, cropping and resizing can change the results.

## Reading the results

The CLI prints results to the terminal by default. With `--json`, it writes one JSON object per image. Check logs for filenames and signature metadata before sharing them. Exit code 0 means the requested checks completed, 1 means at least one file or component could not be checked, and 2 indicates invalid arguments.

- `synthid_screen.score` is the whole-image score. `above_threshold` is true only for scores above 0.5. Check `review` when the score is near the threshold (roughly 0.4–0.6), windows disagree or omitting a window changes the classification.
- `regions` gives 15 scores from left to right, then top to bottom. `columns` gives the number of windows per row. `leave_one_out` reports whole-image scores after omitting each window in turn. These values help assess stability and cannot locate a watermark.
- `c2pa.state` reports the embedded credential check. `openai_issuer` requires a trusted credential and a match against a predefined list of OpenAI issuer names. `openai_ai_creation` also requires a creation action that declares algorithmically generated media. Missing credentials or an unmatched issuer cannot rule out AI generation.

| C2PA state | Meaning |
| --- | --- |
| `trusted` | Signature, content binding and signing chain passed local checks. See `timestamp_trusted` for timestamp trust. |
| `valid_untrusted` | The signature and content match, but the local trust list could not confirm the signing chain. |
| `not_found` | The reader found no embedded credential. |
| `invalid` | Credential validation failed. |
| `incomplete` | The reader could not confirm both the signature and the content binding. |
| `unavailable` | The check could not finish. Check the dependencies, trust lists and input file. |

Verification uses the bundled trust list snapshots. Remote manifest downloads and online OCSP checks are disabled. Certificate trust can change over time. The tool does not upload images or query a database of previously checked files.

## Model changes

| Component | Upstream baseline | This project · v12 |
| --- | --- | --- |
| Input | Center crop after resizing | 15 native-resolution windows, 5 × 3 for landscape or square images and 3 × 5 for portrait images |
| Classifier | ResNet-18, ResNet-34 and EfficientNet-B0 ensemble | Independently trained RBF kernel SVM using residual autocorrelation and spectral features |
| Diagnostics | Whole-image score | Whole-image score, individual window scores and leave-one-window-out checks |
| Provenance | Only pixel classification evaluated here | Separate C2PA, signing chain and content binding results |

We added hard negative examples, including charts and Blender renders, along with individually verified positive examples to reduce sensitivity to visual style. We cannot establish that the model relies exclusively on watermark signals. The v12 classifier uses its own weights and does not reuse the upstream CNN checkpoints.

Each window measures 256 × 256 pixels, or 128 × 128 when the short edge is below 256 pixels. The model averages window features before normalization and classification. The 476 features form three blocks of 60, 288 and 128 dimensions. Their kernel distance weights are 0, 1 and 2, with γ = 0.3. A sigmoid transform converts the decision margin into the displayed score.

### Release contents and privacy

- [weights.npz](weights.npz) contains the frozen v12 normalization parameters, 61 support vectors, dual coefficients and bias. Each support vector holds numerical features from a training example. Three came from privately supplied images. The weights retain these features and should not be treated as fully anonymized.
- [detect.py](detect.py), [screening.py](screening.py) and [credentials.py](credentials.py) provide the CLI, inference and C2PA checks. [test_screen.py](test_screen.py) uses synthetic inputs and requires no dataset download.
- The repository excludes original images, dataset manifests, per-image hash records, training code and individual reports. You can run inference with the supplied files. Retraining and reproducing the full evaluation require additional material. Some public reference images came from [bigdatamark/synthid-research](https://huggingface.co/datasets/bigdatamark/synthid-research).
- [SHA256SUMS](SHA256SUMS) lists file checksums. The tool verifies the weights and both trust lists at runtime. Review the pinned checksums if you replace those files.

## Credits and licensing

**Jacob Ferrari** authored the upstream project. We used [commit 5495e09](https://github.com/newideas99/gpt-image-synthid-detector/tree/5495e09c62dc26112f9a0e6cfab469f9a10f37e3) as the baseline. This downstream project is responsible for the v12 implementation, model and evaluation. The upstream author, OpenAI and Google have not endorsed it.

> Required Notice: Copyright 2026 Jacob Ferrari (github.com/newideas99)

The inference code and weights are available under the [PolyForm Noncommercial License 1.0.0](LICENSE) for noncommercial use only. Retain the license and [NOTICE](NOTICE). Third-party materials remain subject to their respective terms.

C2PA verification uses [c2pa-python 0.39.2](https://pypi.org/project/c2pa-python/0.39.2/), installed separately. The two bundled PEM files are unmodified trust list snapshots from the [Coalition for Content Provenance and Authenticity](https://github.com/c2pa-org/conformance-public/tree/main/trust-list), distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
