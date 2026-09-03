# Malware Visual Intelligence System (MVIS)

* A professional-grade, locally hosted cybersecurity SOC dashboard that simulates advanced AI-based malware analysis through binary visualization and structural inspection.

## Features

- **Binary Visualization:** Converts raw binary files into high-definition grayscale images, allowing analysts to visually inspect the structure of an executable (DOS header, `.text` section, `.data` section, etc.).
- **Grad-CAM Heatmaps:** Simulates explainable AI (XAI) by generating activation heatmaps over the binary image, highlighting "anomalous" regions or highly obfuscated byte blocks.
- **Threat Scoring & Entropy:** Calculates file entropy (randomness) to detect packed or encrypted payloads and computes an aggregate risk score based on structural findings.
- **Mock CNN Engine:** Simulates deep learning predictions using deterministic, hash-based generation to classify files into mock malware families (e.g., *Agent.FYI*, *Allaple.A*, *WannaCry*).
- **Professional SOC UI:** Features a sleek, responsive glassmorphism UI built for defensive cybersecurity operations, complete with threat summaries, analysis timelines, and PDF report generation.

## Technical Stack
- **Backend:** Python, Flask, SQLite
- **Frontend:** Vanilla HTML, CSS (Glassmorphism), JavaScript
- **Processing:** NumPy, Pillow (PIL) for image and byte manipulation

## Installation & Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/harsha401/malawr-anlaysis.git
   cd malawr-anlaysis
   ```

2. **Install the dependencies:**
   Ensure you have Python 3.8+ installed.
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the application:**
   ```bash
   python app.py
   ```
   The dashboard will be available at `http://127.0.0.1:5000`.

## Disclaimer

**Educational Purpose Only.** The Convolutional Neural Network (CNN) predictions and Grad-CAM heatmaps in this current version are simulated (mocked) for demonstration and UI testing purposes. There are no real deep learning models executing inference in the backend. 
