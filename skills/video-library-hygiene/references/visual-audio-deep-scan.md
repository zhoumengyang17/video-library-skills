# Visual / Audio Deep Review (covers, bitmap subtitles, burned-in picture, narration)

> Beyond the three reviews of container tags, text subtitles and cover attachments, four information blind spots remain: the **picture content of cover images**, **bitmap subtitles** (PGS/DVD bitmap, not text), **watermarks/QR codes/text burned into the picture**, and **spoken ads in the audio**. This file records detection methods, toolchains and pitfalls for these four.
> These four are compute-heavy; by default still sample only intro/outro or unique images; all read-only, results to the workdir, checkpoint resume.

## Contents
1. [Cover visual judgement](#1-cover-visual-judgement)
2. [Bitmap subtitle (PGS/DVD bitmap) OCR](#2-bitmap-subtitle-pgsdvd-bitmap-ocr)
3. [Burned-in QR codes / text detection](#3-burned-in-qr-codes--text-detection)
4. [Audio narration ad ASR](#4-audio-narration-ad-asr)
5. [GPU toolchain and model downloads (pitfalls)](#5-gpu-toolchain-and-model-downloads-pitfalls)

## 1. Cover visual judgement

- Byte md5 dedupe only yields "unique images", **it does not judge content**; every unique cover must be visually judged.
- Method: for each unique non-empty cover after dedupe, view with visual Read and classify into four: official film poster / ad-referral image / QR code / unknown (if unreadable, use PIL to validate the file).
- Judgement still follows the four-category rubric: ad-referral images and QR images count as ads; official posters and film stills are kept.
- Results here: 943 image covers → 84 unique non-empty (5 EMPTY); per-image verification found **all official posters, no ads/QR codes**.
- A few images made the Read tool report "Native execution failed" while PIL opened them fine (valid JPEG/dimensions/RGB) — a tool reading issue, not a damaged image.

## 2. Bitmap subtitle (PGS/DVD bitmap) OCR

Text subtitle scans do not cover bitmap subtitles (PGS/DVD); render the bitmap to images first, then OCR.

1. Locate: `ffprobe -show_streams`, take tracks with `codec_type=subtitle` and `codec_name ∈ {hdmv_pgs_subtitle, dvd_subtitle, hdmv_text_subtitle}`, record index/language/title.
2. **Dead ends (verified not working)**: ffmpeg cannot output an in-container PGS track or `.sup` directly as images via image2:
   - bare output reports `Automatic encoder selection failed`;
   - `-c:s png` reports `Invalid encoder type 'png'`;
   - `-c:v png` reports `Output file does not contain any stream` (PGS stays a subtitle stream s, never becomes a video stream).
3. **The working path (verified)**:
   - First extract `.sup`: for mkv use `mkvextract tracks input <idx>:x.sup`; for non-mkv use `ffmpeg -i input -map 0:<idx> -c:s copy x.sup`.
   - Get the `.sup` resolution: width/height from `ffprobe -show_streams x.sup` (default 1920×1080).
   - Overlay onto a black canvas and render to PNG:
     ```
     ffmpeg -f lavfi -i color=black:s=<W>x<H>:r=4 -i x.sup \
       -filter_complex "[0:v][1:s]overlay" -f image2pipe -c:v png -
     ```
   - Split frames by PNG signature (`89 50 4E 47…` start / `IEND` end) and dedupe frames by byte md5.
4. OCR: EasyOCR `Reader(['ch_sim','en'], gpu=True, paragraph=True)`, frame by frame.
5. Routing: reuse the four-category regexes (URL / CONTACT / ATOK), whitelist producers/fansub groups/platforms/disclaimers; e.g. a rendered frame of *American Fiction* shows "Amazon's MGM Studios" = legitimate producer subtitle, not an ad.
6. Scale here: 329 files with bitmap subtitles (328 mkv + 1 ts).

## 3. Burned-in QR codes / text detection

Sample frames to detect referral items burned into the picture; QR codes are the most definitive, then OCR text.

- Sampling range: first 90 seconds + last 90 seconds (only sample the tail when duration >180s), one frame every 3 seconds (`fps=1/3`), scale to 1280×720, mjpeg output on image2pipe, split frames by `FFD8/FFD9`.
- QR codes: `cv2.QRCodeDetector().detectAndDecode` first, `cv2.QRCodeDetectorAruco` as fallback; save hit frames with timestamp and decoded content.
- Burned-in text/watermarks/station logos: run EasyOCR on sampled frames and apply the referral regexes (watermarks/logos are trickier and need manual or visual review).
- **Pipe deadlock pitfall (important)**: reading image2pipe from Popen must use `communicate(timeout=...)`, not a bare `stdout.read()` loop; ffmpeg may hang while seeking to the tail of a large 4K REMUX, and a bare read blocks forever (symptom: python CPU=0, no ffmpeg child process, jsonl stops growing). Add timeouts (240s per segment, 120s for ffprobe); on timeout `kill()` then communicate again to skip.
- The list follows the actually probed container scan results (only renamed/moved paths are valid; old enumeration csv may contain dead paths).

## 4. Audio narration ad ASR

Detect referrals spoken in the intro/outro (URLs, official accounts, join groups, cloud drives, requests etc.).

1. Extract audio: first/last 90 seconds, `ffmpeg -ss … -t 90 -vn -ac 1 -ar 16000 -f s16le -`, read into numpy float32.
2. Recognize: faster-whisper `WhisperModel('Systran/faster-whisper-medium', device='cuda', compute_type='float16')`, `transcribe(language='zh', vad_filter=True, beam_size=5)`.
3. Routing: regex hits on strong referral terms `www/.com/.cn/网址/公众号/微信/加群/qq群/扫码/二维码/夸克/网盘/蓝奏/求片/抖音号/快手/订阅/赞助/…`, with context around the matched word.
4. Conservative: normal outro content like "谢谢观看/鸣谢/出品/字幕组/仅供学习/版权所有" does not count; report only when strong referral terms appear.

## 5. GPU toolchain and model downloads (pitfalls)

- The machine has an NVIDIA GPU (e.g. RTX 5070 Ti 16GB); first confirm `torch.cuda.is_available()`.
- **Pitfall: torch downgraded to CPU build**: `pip install easyocr` dependencies force-replace the cu128 torch with `torch+cpu` (CUDA lost). Restore:
  ```
  pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128 \
    --force-reinstall --no-deps
  ```
  Then confirm `torch.cuda.is_available()=True` and pin versions (faster-whisper 1.2.x, easyocr 1.7.x).
- **EasyOCR models** (directory `~/.EasyOCR/model`, filenames must be exact; a wrong gh-proxy returns only a 9-byte Not Found):
  - Detection: `craft_mlt_25k.zip` (release tag `pre-v1.1.6`)
  - Simplified Chinese: `zh_sim_g2.zip` (release tag `v1.3`, unzips to `zh_sim_g2.pth`, **not** ch_sim.zip)
  - English: `english_g2.zip` (tag `v1.3`, **not** en.zip)
  - Download: most GitHub proxies (ghfast/gh.llkk.cc/ghproxy.net etc.) fail or return 429; direct `github.com/.../releases/download/...` is actually faster — use `curl.exe -L --retry 8 --retry-all-errors`. Note PowerShell's `curl` is an alias for Invoke-WebRequest; you must use `curl.exe`.
- **faster-whisper models**: use mirror `HF_ENDPOINT=https://hf-mirror.com`; the large model.bin over the xet protocol returns 401, so also set `HF_HUB_DISABLE_XET=1`, then `snapshot_download('Systran/faster-whisper-medium')`.
- These model downloads are network IO and can run alongside hard-drive reads; but picture/bitmap-subtitle/audio scans all read the same hard drive sequentially — **never concurrent with each other**, one at a time.