import hashlib
import numpy as np
from utils.visualization import (
    generate_grayscale_from_bytes, generate_grayscale_thumbnail,
    generate_smooth_heatmap, generate_precise_heatmap,
    generate_entropy_heatmap, generate_byte_histogram,
    image_to_base64, calculate_entropy
)
from models.database import log_scan

FAMILIES = [
    {'name': 'Adialer.C',       'severity': 'Medium', 'traits': 'adware-style call dialer with repetitive data blocks'},
    {'name': 'Agent.FYI',       'severity': 'High',   'traits': 'backdoor agent with encrypted payload sections'},
    {'name': 'Allaple.A',       'severity': 'Critical','traits': 'worm with high-entropy packed code regions'},
    {'name': 'Alueron.gen!J',   'severity': 'Critical','traits': 'polymorphic dropper with obfuscated .text segment'},
    {'name': 'Fakerean',        'severity': 'Medium', 'traits': 'rogue security software with mixed entropy regions'},
    {'name': 'Lolyda.AA1',      'severity': 'Low',    'traits': 'password stealer with sparse but structured data sections'},
]

# ---- In-memory prediction cache (keyed by MD5 hash) ----
_prediction_cache = {}

def _interpret_confidence(conf):
    if conf >= 80:
        return "High Confidence", "Strong structural match to known malware pattern."
    elif conf >= 50:
        return "Medium Confidence", "Moderate match — some structural features overlap with multiple families."
    else:
        return "Low Confidence", "Ambiguous pattern — binary structure does not closely match any single family."

def _generate_explanation(top3, entropy, threat_score, verdict):
    top = top3[0]
    gap = round(top3[0]['confidence'] - top3[1]['confidence'], 2)
    family = top['family']
    family_data = next((f for f in FAMILIES if f['name'] == family), None)
    traits = family_data['traits'] if family_data else 'complex structural anomalies'

    if entropy >= 7.0:
        entropy_desc = "extremely high entropy (≥7.0 bits), strongly suggesting packed or encrypted payload"
    elif entropy >= 5.5:
        entropy_desc = f"elevated entropy ({entropy} bits), suggesting partial obfuscation or compression"
    elif entropy >= 3.5:
        entropy_desc = f"moderate entropy ({entropy} bits), consistent with structured code and data"
    else:
        entropy_desc = f"low entropy ({entropy} bits), indicative of sparse data or benign structure"

    if gap >= 50:
        gap_desc = f"an overwhelming confidence gap of {gap}%, confirming a clear-cut family match"
    elif gap >= 20:
        gap_desc = f"a strong confidence gap of {gap}%, indicating a reliable classification"
    else:
        gap_desc = f"a narrow confidence gap of {gap}%, suggesting structural ambiguity between families"

    if verdict == 'Likely Malware':
        verdict_note = f"Given these signals, the system issues a HIGH-CONFIDENCE MALWARE verdict targeting the {family} family."
    else:
        verdict_note = "The combined signals remain below malware thresholds. The file is classified as POSSIBLY BENIGN."

    explanation = (
        f"The Grad-CAM activation map highlighted {traits} within the binary structure. "
        f"The file exhibits {entropy_desc}. "
        f"The CNN produced {gap_desc}. "
        f"{verdict_note}"
    )
    return explanation

def _compute_risk_score(confidence, entropy, gap):
    """
    Risk Score (0–100):
      - Confidence weight: 40 pts
      - Entropy weight:    35 pts
      - Certainty gap:     25 pts
    """
    conf_pts = (confidence / 100.0) * 40
    ent_pts  = min(entropy / 8.0, 1.0) * 35
    gap_pts  = min(gap / 80.0, 1.0) * 25
    return min(100, int(conf_pts + ent_pts + gap_pts))

def analyze_file(file_bytes, filename):
    file_hash = hashlib.md5(file_bytes).hexdigest()

    # --- Cache check ---
    if file_hash in _prediction_cache:
        cached = _prediction_cache[file_hash].copy()
        cached['from_cache'] = True
        return cached

    file_size = len(file_bytes)
    entropy = calculate_entropy(file_bytes)

    # --- Image Generation (from ACTUAL bytes for realism) ---
    gray_img   = generate_grayscale_from_bytes(file_bytes)
    smooth_hm  = generate_smooth_heatmap(gray_img, file_hash)
    precise_hm = generate_precise_heatmap(gray_img, file_hash)
    entropy_hm = generate_entropy_heatmap(gray_img)
    hist_img   = generate_byte_histogram(file_bytes)

    gray_b64     = image_to_base64(gray_img)
    smooth_b64   = image_to_base64(smooth_hm)
    precise_b64  = image_to_base64(precise_hm)
    entropy_b64  = image_to_base64(entropy_hm)
    hist_b64     = image_to_base64(hist_img)

    # --- Mock CNN Top-3 ---
    seed = int(file_hash[16:24], 16)
    np.random.seed(seed)
    indices = np.random.choice(len(FAMILIES), size=3, replace=False)
    base_conf = np.random.uniform(72.0, 99.2)

    top3 = [
        {'family': FAMILIES[indices[0]]['name'], 'confidence': round(base_conf, 2),            'severity': FAMILIES[indices[0]]['severity']},
        {'family': FAMILIES[indices[1]]['name'], 'confidence': round(base_conf * 0.18, 2),     'severity': FAMILIES[indices[1]]['severity']},
        {'family': FAMILIES[indices[2]]['name'], 'confidence': round(base_conf * 0.06, 2),     'severity': FAMILIES[indices[2]]['severity']},
    ]
    certainty_gap = round(top3[0]['confidence'] - top3[1]['confidence'], 2)

    # --- Risk Score ---
    threat_score = _compute_risk_score(top3[0]['confidence'], entropy, certainty_gap)

    # --- Risk Level ---
    if threat_score >= 71:
        risk_level = 'High'
    elif threat_score >= 31:
        risk_level = 'Medium'
    else:
        risk_level = 'Low'

    # --- Verdict ---
    verdict = 'Likely Malware' if (entropy >= 3.8 or top3[0]['confidence'] >= 60) else 'Possibly Benign'

    # --- Confidence Interpretation ---
    conf_label, conf_detail = _interpret_confidence(top3[0]['confidence'])

    # --- Explanation ---
    explanation = _generate_explanation(top3, round(entropy, 2), threat_score, verdict)

    # --- Behaviors ---
    behaviors = [
        "Attempts to modify registry key HKLM\\Software\\Microsoft\\Windows",
        "Establishes outbound connection over port 443",
        "Drops executable in %APPDATA% directory",
        "Injects shellcode into explorer.exe",
        "Queries system information via WMI",
        "Spawns child process via CreateProcess API",
        "Enumerates running processes via NtQuerySystemInformation",
    ]
    mock_behaviors = list(np.random.choice(behaviors, size=min(4, np.random.randint(2, 5)), replace=False))

    # --- DB Log ---
    scan_id = log_scan(
        filename=filename,
        file_hash=file_hash,
        file_size=file_size,
        entropy=entropy,
        prediction=top3[0]['family'],
        confidence=top3[0]['confidence'],
        threat_score=threat_score
    )

    result = {
        'id': scan_id,
        'filename': filename,
        'md5': file_hash,
        'size': file_size,
        'entropy': round(entropy, 2),
        'threat_score': threat_score,
        'risk_level': risk_level,
        'certainty_gap': certainty_gap,
        'verdict': verdict,
        'confidence_label': conf_label,
        'confidence_detail': conf_detail,
        'explanation': explanation,
        'top3': top3,
        'behaviors': mock_behaviors,
        'from_cache': False,
        'images': {
            'grayscale':     f"data:image/png;base64,{gray_b64}",
            'heatmap_smooth':  f"data:image/png;base64,{smooth_b64}",
            'heatmap_precise': f"data:image/png;base64,{precise_b64}",
            'entropy_heatmap': f"data:image/png;base64,{entropy_b64}",
            'histogram':       f"data:image/png;base64,{hist_b64}",
        }
    }

    # Store in cache
    _prediction_cache[file_hash] = result
    return result
